from django.contrib import admin

from .models import Book, Borrowing, Category


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ["name", "id"]
    search_fields = ["name"]
    list_filter = ["name"]


@admin.register(Book)
class BookAdmin(admin.ModelAdmin):
    list_display = ["title", "author", "category", "year", "pages"]
    search_fields = ["title", "author"]
    list_filter = ["category", "year"]


@admin.register(Borrowing)
class BorrowingAdmin(admin.ModelAdmin):
    list_display = ["book", "user", "issued_on", "returned_on", "status"]
    search_fields = ["book__title", "user__username"]
    list_filter = ["status", "issued_on"]

    # В админке можно просматривать журнал. Возврат делает сам читатель.
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
