from datetime import timedelta
from secrets import token_urlsafe

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from library.models import Book, Borrowing, Category


class Command(BaseCommand):
    help = "Заполняет пустую библиотеку учебными данными"

    @transaction.atomic
    def handle(self, *args, **options):
        if Book.objects.exists() or Category.objects.exists() or User.objects.filter(
            username__in=["reader1", "reader2", "librarian"]
        ).exists():
            self.stdout.write("Уже есть книги, категории или демо-пользователи. Данные не изменены.")
            return

        classic = Category.objects.create(name="Классика")
        fantasy = Category.objects.create(name="Фантастика")
        travel = Category.objects.create(name="Приключения")
        data = [
            ("Евгений Онегин", "Александр Пушкин", classic, 1833, 224, "Роман в стихах о любви, дружбе и выборе Татьяны Лариной."),
            ("Капитанская дочка", "Александр Пушкин", classic, 1836, 160, "Молодой офицер Пётр Гринёв попадает в самый разгар восстания."),
            ("Белый пароход", "Чингиз Айтматов", classic, 1970, 128, "Мальчик живёт на лесном кордоне и мечтает увидеть отца."),
            ("Абай жолы. Книга первая", "Мухтар Ауэзов", classic, 1942, 480, "Юный Абай возвращается из города и знакомится с жизнью родного аула."),
            ("Машина времени", "Герберт Уэллс", fantasy, 1895, 144, "Изобретатель отправляется в далёкое будущее Земли."),
            ("Война миров", "Герберт Уэллс", fantasy, 1898, 256, "Очевидец рассказывает о первых днях вторжения марсиан."),
            ("Дети капитана Гранта", "Жюль Верн", travel, 1868, 640, "Обрывок письма становится ключом к поискам пропавшего капитана."),
            ("Солярис", "Станислав Лем", fantasy, 1961, 288, "На орбитальной станции психолог пытается понять природу разумного океана."),
            ("Остров сокровищ", "Роберт Льюис Стивенсон", travel, 1883, 320, "Джим Хокинс находит старую карту и отправляется в морское путешествие."),
            ("Вокруг света за 80 дней", "Жюль Верн", travel, 1873, 240, "Филеас Фогг и его слуга Паспарту спешат обогнуть земной шар."),
        ]
        books = []
        for title, author, category, year, pages, description in data:
            books.append(Book.objects.create(title=title, author=author, category=category,
                                             year=year, pages=pages, description=description))

        users = []
        for name in ["reader1", "reader2", "librarian"]:
            password = token_urlsafe(12)
            if name == "librarian":
                user = User.objects.create_superuser(username=name, password=password)
            else:
                user = User.objects.create_user(username=name, password=password)
            users.append(user)
            self.stdout.write(f"{name}  {password}")

        today = timezone.localdate()
        for user, current, previous in [(users[0], books[8], books[0]), (users[1], books[4], books[7])]:
            Borrowing.objects.create(user=user, book=current, issued_on=today - timedelta(days=2))
            Borrowing.objects.create(user=user, book=previous, issued_on=today - timedelta(days=12),
                                     returned_on=today - timedelta(days=4), status=Borrowing.RETURNED)
