from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, transaction
from django.db.models import Avg, Count, Max, Q
from django.db.models.deletion import ProtectedError
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST
from django.views.generic import ListView

from .forms import BookForm
from .models import Book, Borrowing, Category


def books_with_status():
    # У книги либо одна активная выдача, либо ни одной.
    return Book.objects.select_related("category").annotate(
        busy=Count("borrowings", filter=Q(borrowings__status=Borrowing.ISSUED))
    )


def home(request):
    books = books_with_status().order_by("-id")[:3]
    return render(request, "home.html", {"books": books})


class BookListView(ListView):
    template_name = "catalog.html"
    context_object_name = "books"

    def get_queryset(self):
        books = books_with_status()
        params = self.request.GET
        query = params.get("q", "").strip()
        category = params.get("category", "")
        if query:
            books = books.filter(Q(title__icontains=query) | Q(author__icontains=query))
        if category:
            if not category.isdecimal() or len(category) > 18:
                return books.none()
            books = books.filter(category_id=int(category))

        # Разрешаем только варианты из выпадающего списка.
        sort = params.get("sort", "title")
        if sort not in ["title", "-title", "year", "-year"]:
            sort = "title"
        return books.order_by(sort, "id")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["categories"] = Category.objects.all()
        return context


def detail(request, pk):
    book = get_object_or_404(books_with_status(), pk=pk)
    mine = None
    if request.user.is_authenticated:
        mine = book.borrowings.filter(user=request.user, status=Borrowing.ISSUED).first()
    return render(request, "detail.html", {"book": book, "mine": mine})


@login_required
def book_form(request, pk=None):
    if not request.user.is_superuser:
        raise PermissionDenied
    book = get_object_or_404(Book, pk=pk) if pk else None
    title = "Редактирование книги" if book else "Новая книга"
    form = BookForm(instance=book)
    if request.method == "POST":
        # Если передан instance, форма обновляет существующую книгу.
        form = BookForm(request.POST, instance=book)
        if form.is_valid():
            book = form.save()
            return redirect("detail", pk=book.pk)
    return render(request, "form.html", {"form": form, "title": title, "button": "Сохранить"})


@login_required
def delete_book(request, pk):
    if not request.user.is_superuser:
        raise PermissionDenied
    book = get_object_or_404(Book, pk=pk)
    if request.method == "POST":
        try:
            book.delete()
        except ProtectedError:
            messages.error(request, "У книги есть история выдач. Удаление невозможно.")
            return redirect("detail", pk=pk)
        messages.success(request, "Книга удалена.")
        return redirect("catalog")
    return render(request, "delete.html", {"book": book})


@login_required
@require_POST
def borrow(request, pk):
    book = get_object_or_404(Book, pk=pk)
    if book.borrowings.filter(status=Borrowing.ISSUED).exists():
        messages.error(request, "Книга уже выдана.")
    else:
        try:
            with transaction.atomic():
                Borrowing.objects.create(book=book, user=request.user)
            messages.success(request, "Книга добавлена в личный кабинет.")
        except IntegrityError:
            # Другой читатель успел взять книгу между проверкой и записью.
            messages.error(request, "Книгу уже взял другой читатель.")
    return redirect("detail", pk=pk)


@login_required
@require_POST
def return_book(request, pk):
    # Ищем только свою незавершённую выдачу.
    item = get_object_or_404(Borrowing, pk=pk, user=request.user, status=Borrowing.ISSUED)
    item.status = Borrowing.RETURNED
    item.returned_on = timezone.localdate()
    item.save()
    messages.success(request, "Книга возвращена.")
    return redirect("profile")


def register(request):
    form = UserCreationForm()
    if request.method == "POST":
        form = UserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            return redirect("profile")
    return render(request, "form.html", {
        "title": "Регистрация", "form": form, "button": "Создать аккаунт",
    })


@login_required
def profile(request):
    items = Borrowing.objects.filter(user=request.user, status=Borrowing.ISSUED).select_related("book")
    return render(request, "account.html", {"items": items})


@login_required
def history(request):
    items = Borrowing.objects.filter(user=request.user).select_related("book")
    return render(request, "account.html", {"items": items, "history": True})


def statistics(request):
    totals = Book.objects.aggregate(count=Count("id"), average=Avg("pages"), maximum=Max("pages"))
    categories = Category.objects.annotate(total=Count("books"))
    return render(request, "statistics.html", {"totals": totals, "categories": categories})
