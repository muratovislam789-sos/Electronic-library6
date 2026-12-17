from django.contrib.auth.views import LoginView, LogoutView
from django.urls import path

from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("books/", views.BookListView.as_view(), name="catalog"),
    path("books/add/", views.book_form, name="add"),
    path("books/<int:pk>/", views.detail, name="detail"),
    path("books/<int:pk>/edit/", views.book_form, name="edit"),
    path("books/<int:pk>/delete/", views.delete_book, name="delete"),
    path("books/<int:pk>/borrow/", views.borrow, name="borrow"),
    path("return/<int:pk>/", views.return_book, name="return"),
    path("register/", views.register, name="register"),
    path("login/", LoginView.as_view(template_name="form.html", extra_context={"title": "Вход", "button": "Войти"}), name="login"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("profile/", views.profile, name="profile"),
    path("history/", views.history, name="history"),
    path("statistics/", views.statistics, name="statistics"),
]
