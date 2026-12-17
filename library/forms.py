from django import forms

from .models import Book


class BookForm(forms.ModelForm):
    class Meta:
        model = Book
        fields = ["title", "author", "category", "year", "pages", "description"]
        widgets = {"description": forms.Textarea(attrs={"rows": 4})}
