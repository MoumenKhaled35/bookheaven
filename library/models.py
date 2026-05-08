from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone
from decimal import Decimal

class Category(models.Model):
    name = models.CharField(max_length=100)
    icon = models.CharField(max_length=60, default='fas fa-book')
    description = models.TextField(blank=True)
    def __str__(self): return self.name
    class Meta: verbose_name_plural = "Categories"

class Book(models.Model):
    LANG = [('ar','Arabic'),('en','English'),('fr','French'),('de','German'),('other','Other')]
    title = models.CharField(max_length=200)
    author = models.CharField(max_length=200)
    description = models.TextField()
    category = models.ForeignKey(Category, on_delete=models.SET_NULL, null=True)
    cover_image = models.ImageField(upload_to='book_covers/', blank=True, null=True)
    cover_url = models.URLField(blank=True, null=True, max_length=600)
    total_copies = models.PositiveIntegerField(default=1)
    available_copies = models.PositiveIntegerField(default=1)
    isbn = models.CharField(max_length=25, unique=True, blank=True, null=True)
    published_year = models.IntegerField(blank=True, null=True)
    publisher = models.CharField(max_length=200, blank=True)
    language = models.CharField(max_length=10, choices=LANG, default='en')
    pages = models.PositiveIntegerField(blank=True, null=True)
    price = models.DecimalField(max_digits=8, decimal_places=2, default=0.00)
    discount_percent = models.PositiveIntegerField(default=0)
    featured = models.BooleanField(default=False)
    new_arrival = models.BooleanField(default=False)
    bestseller = models.BooleanField(default=False)
    rating = models.DecimalField(max_digits=3, decimal_places=1, default=0.0)
    added_date = models.DateTimeField(auto_now_add=True)

    def __str__(self): return self.title
    def is_available(self): return self.available_copies > 0
    def discounted_price(self):
        if self.discount_percent > 0:
            return round(self.price * Decimal(1 - self.discount_percent / 100), 2)
        return self.price
    def cover(self):
        if self.cover_image: return self.cover_image.url
        if self.cover_url: return self.cover_url
        return None
    def stars(self):
        r = float(self.rating)
        full = int(r); half = 1 if r - full >= 0.5 else 0; empty = 5 - full - half
        return '★'*full + ('½' if half else '') + '☆'*empty

class BorrowRecord(models.Model):
    STATUS = [('borrowed','Borrowed'),('returned','Returned'),('overdue','Overdue')]
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    book = models.ForeignKey(Book, on_delete=models.CASCADE)
    borrow_date = models.DateTimeField(default=timezone.now)
    due_date = models.DateTimeField()
    return_date = models.DateTimeField(blank=True, null=True)
    status = models.CharField(max_length=10, choices=STATUS, default='borrowed')
    price_paid = models.DecimalField(max_digits=8, decimal_places=2, default=0.00)
    def __str__(self): return f"{self.user.username} — {self.book.title}"
    def is_overdue(self): return self.status == 'borrowed' and timezone.now() > self.due_date

class UserProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    phone = models.CharField(max_length=20, blank=True)
    address = models.TextField(blank=True)
    max_borrow_limit = models.PositiveIntegerField(default=3)
    def __str__(self): return f"{self.user.username}'s profile"
    def active_borrows(self): return BorrowRecord.objects.filter(user=self.user, status__in=['borrowed','overdue']).count()
    def can_borrow(self): return self.active_borrows() < self.max_borrow_limit
