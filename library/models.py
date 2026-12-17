from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone


def check_year(year):
    if year > timezone.localdate().year:
        raise ValidationError("Год публикации не может быть в будущем.")


class Category(models.Model):
    name = models.CharField("Название категории", max_length=100, unique=True)

    class Meta:
        verbose_name = "категория"
        verbose_name_plural = "Категории"
        ordering = ["name"]

    def __str__(self):
        return self.name


class Book(models.Model):
    title = models.CharField("Название", max_length=200)
    author = models.CharField("Автор", max_length=150)
    description = models.TextField("Описание")
    category = models.ForeignKey(Category, on_delete=models.PROTECT,
                                 related_name="books", verbose_name="Категория")
    year = models.PositiveSmallIntegerField("Год публикации",
                                            validators=[MinValueValidator(1), check_year])
    pages = models.PositiveIntegerField("Количество страниц", validators=[MinValueValidator(1)])

    class Meta:
        verbose_name = "книга"
        verbose_name_plural = "Книги"

    def __str__(self):
        return self.title


class Borrowing(models.Model):
    ISSUED = "issued"
    RETURNED = "returned"
    STATUSES = [(ISSUED, "Выдана"), (RETURNED, "Возвращена")]

    user = models.ForeignKey(User, on_delete=models.CASCADE, verbose_name="Читатель")
    book = models.ForeignKey(Book, on_delete=models.PROTECT,
                             related_name="borrowings", verbose_name="Книга")
    issued_on = models.DateField("Дата выдачи", default=timezone.localdate)
    returned_on = models.DateField("Дата возврата", null=True, blank=True)
    status = models.CharField("Статус", max_length=10, choices=STATUSES, default=ISSUED)

    class Meta:
        verbose_name = "выдача"
        verbose_name_plural = "Выдачи"
        ordering = ["-issued_on", "-id"]
        # Даже при двух одновременных запросах книгу получит только один читатель.
        constraints = [
            models.UniqueConstraint(
                fields=["book"], condition=models.Q(status="issued"),
                name="one_active_borrowing",
                violation_error_message="Эта книга уже выдана.",
            )
        ]

    def clean(self):
        if self.status == self.ISSUED and self.returned_on:
            raise ValidationError("Для выданной книги оставьте дату возврата пустой.")
        if self.status == self.RETURNED and not self.returned_on:
            raise ValidationError("Укажите дату возврата.")
        if self.returned_on and self.issued_on and self.returned_on < self.issued_on:
            raise ValidationError("Возврат не может быть раньше выдачи.")

    def __str__(self):
        return f"{self.book} — {self.user}"
