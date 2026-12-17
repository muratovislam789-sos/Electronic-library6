from django.contrib.auth.models import User
from django.db import IntegrityError, transaction
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from .models import Book, Borrowing, Category


class LibraryTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.reader = User.objects.create_user("reader")
        cls.other = User.objects.create_user("other")
        cls.admin = User.objects.create_superuser("manager")
        cls.category = Category.objects.create(name="Фантастика")
        cls.data = dict(title="Солярис", author="Станислав Лем", description="Роман",
                        year=1961, pages=250, category=cls.category.pk)
        cls.book = Book.objects.create(**dict(cls.data, category=cls.category))

    def test_guest(self):
        for name in ["home", "catalog", "statistics", "register", "login"]:
            self.assertEqual(self.client.get(reverse(name)).status_code, 200)
        self.assertContains(self.client.get(reverse("detail", args=[self.book.pk])), "Солярис")
        for name in ["profile", "history", "add"]:
            self.assertRedirects(self.client.get(reverse(name)), "/login/?next=" + reverse(name))
        self.assertEqual(self.client.post(reverse("borrow", args=[self.book.pk])).status_code, 302)
        self.assertFalse(Borrowing.objects.exists())

    def test_accounts(self):
        password = "Read-2026-Example!"
        data = dict(username="new_reader", password1=password, password2=password)
        self.assertRedirects(self.client.post("/register/", data), "/profile/")
        self.assertContains(self.client.get("/profile/"), "new_reader")
        self.assertRedirects(self.client.post("/logout/"), "/")
        self.assertContains(self.client.post("/register/", data), "errorlist")
        self.assertRedirects(self.client.post("/login/", {"username": "new_reader", "password": password}), "/profile/")

    def test_access(self):
        self.client.force_login(self.reader)
        for path in ["/books/add/", f"/books/{self.book.pk}/edit/", f"/books/{self.book.pk}/delete/"]:
            self.assertEqual(self.client.get(path).status_code, 403)
            self.assertEqual(self.client.post(path, self.data).status_code, 403)
        self.assertEqual(Book.objects.count(), 1)

    def test_admin_crud(self):
        self.client.force_login(self.admin)
        for model in ["book", "category", "borrowing"]:
            self.assertEqual(self.client.get(f"/admin/library/{model}/").status_code, 200)
        self.assertContains(self.client.get("/books/add/"), "Сохранить")
        self.assertContains(self.client.post("/books/add/", dict(self.data, pages=0, year=3000)), "errorlist")
        self.assertEqual(Book.objects.count(), 1)
        self.client.post("/books/add/", dict(self.data, title="Новая"))
        book = Book.objects.get(title="Новая")
        url = f"/books/{book.pk}/"
        self.assertContains(self.client.get(url + "edit/"), "Новая")
        self.assertRedirects(self.client.post(url + "edit/", self.data), url)
        self.assertContains(self.client.get(url + "delete/"), "Солярис")
        self.assertRedirects(self.client.post(url + "delete/"), "/books/")
        self.assertFalse(Book.objects.filter(pk=book.pk).exists())

    def test_borrowing(self):
        self.client.force_login(self.reader)
        url = reverse("borrow", args=[self.book.pk])
        self.assertEqual(self.client.get(url).status_code, 405)
        self.assertContains(self.client.post(url, follow=True), "Вернуть книгу")
        item = Borrowing.objects.get()
        back = reverse("return", args=[item.pk])
        self.client.force_login(self.other)
        self.assertNotContains(self.client.get("/history/"), "Солярис")
        self.assertNotContains(self.client.get("/profile/"), "Солярис")
        self.assertEqual(self.client.post(back).status_code, 404)
        self.assertContains(self.client.post(url, follow=True), "уже выдана")
        self.assertEqual(Borrowing.objects.count(), 1)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Borrowing.objects.create(user=self.other, book=self.book)
        self.client.force_login(self.reader)
        self.assertEqual(self.client.get(back).status_code, 405)
        self.assertRedirects(self.client.post(back), "/profile/")
        item.refresh_from_db()
        self.assertEqual(item.returned_on, timezone.localdate())
        self.assertContains(self.client.get("/history/"), "Возвращена")
        self.assertEqual(self.client.post(back).status_code, 404)
        self.client.post(url)
        self.assertEqual(Borrowing.objects.count(), 2)
        self.client.force_login(self.admin)
        self.assertEqual(self.client.post(f"/admin/library/borrowing/{item.pk}/change/").status_code, 403)
        self.assertContains(self.client.post(reverse("delete", args=[self.book.pk]), follow=True), "Удаление невозможно")

    def test_csrf(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.reader)
        self.assertEqual(client.post(reverse("borrow", args=[self.book.pk])).status_code, 403)

    def test_search_and_stats(self):
        cat = Category.objects.create(name="Классика")
        Book.objects.create(**dict(self.data, category=cat, pages=150))
        Book.objects.create(**dict(self.data, category=self.category, title="Эдем", year=1959, pages=200))
        params = {"q": "лЕм", "category": self.category.pk, "sort": "year"}
        books = self.client.get("/books/", params).context["books"]
        self.assertEqual([b.title for b in books], ["Эдем", "Солярис"])
        self.assertContains(self.client.get("/books/", {"q": "ЛЯРИ"}), "Солярис")
        self.assertContains(self.client.get("/books/", {"q": "xyz"}), "Книги не найдены")
        context = self.client.get("/statistics/").context
        self.assertEqual(context["totals"], {"count": 3, "average": 200, "maximum": 250})
        self.assertEqual(context["categories"].get(pk=cat.pk).total, 1)
