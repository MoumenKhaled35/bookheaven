from django.contrib import admin
from django.utils.html import format_html
from django.db.models import Sum, Count
from .models import Book, Category, BorrowRecord, UserProfile
from django.utils.safestring import mark_safe

# ── Category ──────────────────────────────────────────────────────────────────
@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display  = ['name', 'icon', 'description', 'book_count']
    search_fields = ['name']

    def book_count(self, obj):
        n = obj.book_set.count()
        return format_html('<b style="color:#4f46e5">{}</b>', n)
    book_count.short_description = '# Books'


# ── Book ──────────────────────────────────────────────────────────────────────
@admin.register(Book)
class BookAdmin(admin.ModelAdmin):
    list_display       = ['cover_thumb', 'title', 'author', 'category',
                          'price_col', 'stock_col', 'badges_col', 'rating', 'added_date']
    list_display_links = ['title']
    list_filter        = ['category', 'featured', 'bestseller', 'new_arrival', 'language']
    search_fields      = ['title', 'author', 'isbn', 'publisher']
    ordering           = ['-added_date']
    list_per_page      = 25
    actions = ['delete_selected', 'mark_featured', 'unmark_featured',
               'mark_bestseller', 'mark_new_arrival', 'clear_discount']

    fieldsets = (
        ('📖 Basic Information', {
            'fields': ('title', 'author', 'description', 'category', 'isbn')
        }),
        ('🖼️ Cover Image', {
            'fields': ('cover_image', 'cover_url'),
            'classes': ('collapse',),
            'description': 'Upload a file OR paste a URL — uploaded file takes priority.'
        }),
        ('📋 Book Details', {
            'fields': ('published_year', 'publisher', 'language', 'pages', 'rating')
        }),
        ('💰 Stock & Pricing', {
            'fields': ('total_copies', 'available_copies', 'price', 'discount_percent')
        }),
        ('⭐ Feature Flags', {
            'fields': ('featured', 'bestseller', 'new_arrival')
        }),
    )

    def cover_thumb(self, obj):
        url = obj.cover()
        if url:
            return format_html(
                '<img src="{}" style="width:42px;height:58px;object-fit:cover;'
                'border-radius:6px;box-shadow:0 2px 8px rgba(0,0,0,.4);">', url)
        return format_html(
            '<div style="width:42px;height:58px;background:linear-gradient(135deg,#1a1a2e,#4f46e5);'
            'border-radius:6px;display:flex;align-items:center;'
            'justify-content:center;font-size:1.4rem;">📚</div>')
    cover_thumb.short_description = ''

    def price_col(self, obj):
        if obj.discount_percent > 0:
            return format_html(
                '<div style="font-size:.75rem;text-decoration:line-through;color:#aaa">${}</div>'
                '<b style="color:#e94560">${}</b> '
                '<span style="background:#e94560;color:#fff;padding:1px 6px;'
                'border-radius:8px;font-size:.7rem">-{}%</span>',
                obj.price,
                obj.discounted_price(),
                obj.discount_percent
            )
        return format_html('<b>${}</b>', obj.price)
    price_col.short_description = 'Price'

    def stock_col(self, obj):
        color = ('#22c55e' if obj.available_copies > 2
                 else '#f59e0b' if obj.available_copies > 0
                 else '#ef4444')
        return format_html(
            '<span style="color:{};font-weight:bold">{}</span>'
            '<span style="color:#aaa"> /{}</span>',
            color, obj.available_copies, obj.total_copies)
    stock_col.short_description = 'Stock'

    def badges_col(self, obj):
        out = ''
        if obj.featured:
            out += '<span style="background:#4f46e5;color:#fff;padding:2px 7px;border-radius:8px;font-size:.68rem;margin:1px;display:inline-block">⭐ Featured</span>'
        if obj.bestseller:
            out += '<span style="background:#f59e0b;color:#000;padding:2px 7px;border-radius:8px;font-size:.68rem;margin:1px;display:inline-block">🔥 Best</span>'
        if obj.new_arrival:
            out += '<span style="background:#22c55e;color:#fff;padding:2px 7px;border-radius:8px;font-size:.68rem;margin:1px;display:inline-block">🆕 New</span>'
        return mark_safe(out) if out else mark_safe('<span style="color:#aaa">—</span>')
    badges_col.short_description = 'Flags'

    @admin.action(description='⭐ Mark selected as Featured')
    def mark_featured(self, request, queryset):
        updated = queryset.update(featured=True)
        self.message_user(request, f'{updated} book(s) marked as Featured.')

    @admin.action(description='✖ Remove Featured from selected')
    def unmark_featured(self, request, queryset):
        updated = queryset.update(featured=False)
        self.message_user(request, f'{updated} book(s) removed from Featured.')

    @admin.action(description='🔥 Mark selected as Bestseller')
    def mark_bestseller(self, request, queryset):
        updated = queryset.update(bestseller=True)
        self.message_user(request, f'{updated} book(s) marked as Bestseller.')

    @admin.action(description='🆕 Mark selected as New Arrival')
    def mark_new_arrival(self, request, queryset):
        updated = queryset.update(new_arrival=True)
        self.message_user(request, f'{updated} book(s) marked as New Arrival.')

    @admin.action(description='🏷️ Clear discount from selected')
    def clear_discount(self, request, queryset):
        updated = queryset.update(discount_percent=0)
        self.message_user(request, f'Discount cleared from {updated} book(s).')

    def has_add_permission(self, request):
        return True

    def has_change_permission(self, request, obj=None):
        return True

    def has_delete_permission(self, request, obj=None):
        return True


# ── BorrowRecord ──────────────────────────────────────────────────────────────
@admin.register(BorrowRecord)
class BorrowRecordAdmin(admin.ModelAdmin):
    list_display    = ['user', 'book_col', 'borrow_date', 'due_date',
                       'return_date', 'status_col', 'price_paid']
    list_filter     = ['status']
    search_fields   = ['user__username', 'book__title']
    date_hierarchy  = 'borrow_date'
    readonly_fields = ['borrow_date']
    actions         = ['delete_selected']

    def book_col(self, obj):
        return format_html('<b>{}</b>', obj.book.title)
    book_col.short_description = 'Book'

    def status_col(self, obj):
        colors = {'borrowed': '#4f46e5', 'returned': '#22c55e', 'overdue': '#ef4444'}
        return format_html(
            '<span style="background:{};color:#fff;padding:3px 12px;'
            'border-radius:12px;font-size:.8rem;font-weight:600">{}</span>',
            colors.get(obj.status, '#aaa'), obj.get_status_display())
    status_col.short_description = 'Status'


# ── UserProfile ───────────────────────────────────────────────────────────────
@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display  = ['user', 'phone', 'max_borrow_limit', 'active_col', 'can_borrow_col']
    search_fields = ['user__username', 'user__email']

    def active_col(self, obj):
        n = obj.active_borrows()
        color = '#ef4444' if n >= obj.max_borrow_limit else '#22c55e'
        return format_html('<b style="color:{}">{}</b>', color, n)
    active_col.short_description = 'Active Borrows'

    def can_borrow_col(self, obj):
        if obj.can_borrow():
            return mark_safe('<span style="color:#22c55e;font-weight:bold">✔ Yes</span>')
        return mark_safe('<span style="color:#ef4444;font-weight:bold">✘ No</span>')
    can_borrow_col.short_description = 'Can Borrow'


# ── Dashboard stats injected into admin index ─────────────────────────────────
_orig_index = admin.site.__class__.index


def _dash_index(self, request, extra_context=None):
    extra_context = extra_context or {}
    extra_context.update({
        'dash_books':     Book.objects.count(),
        'dash_copies':    Book.objects.aggregate(t=Sum('total_copies'))['t'] or 0,
        'dash_available': Book.objects.aggregate(a=Sum('available_copies'))['a'] or 0,
        'dash_borrowed':  BorrowRecord.objects.filter(status__in=['borrowed', 'overdue']).count(),
        'dash_overdue':   BorrowRecord.objects.filter(status='overdue').count(),
        'dash_returned':  BorrowRecord.objects.filter(status='returned').count(),
        'dash_revenue':   BorrowRecord.objects.aggregate(r=Sum('price_paid'))['r'] or 0,
        'dash_users':     UserProfile.objects.count(),
        'dash_recent':    BorrowRecord.objects.select_related('user', 'book').order_by('-borrow_date')[:10],
        'dash_popular':   Book.objects.annotate(bc=Count('borrowrecord')).order_by('-bc')[:6],
        'dash_low_stock': Book.objects.filter(available_copies__lte=2).order_by('available_copies')[:6],
        'dash_top_rev':   Book.objects.annotate(
                              rev=Sum('borrowrecord__price_paid')
                          ).order_by('-rev')[:5],
    })
    return _orig_index(self, request, extra_context)


admin.site.__class__.index = _dash_index
admin.site.site_header  = '📚 Digital Book Haven — Admin'
admin.site.site_title   = 'Book Haven'
admin.site.index_title  = 'Dashboard'