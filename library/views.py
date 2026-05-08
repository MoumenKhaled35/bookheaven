from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib import messages
from django.http import JsonResponse
from django.utils import timezone
from datetime import timedelta
from django.views.decorators.http import require_POST
from django.db.models import Q
from .models import Book, Category, BorrowRecord, UserProfile

def home(request):
    categories = Category.objects.all()
    featured = Book.objects.filter(featured=True)[:8]
    bestsellers = Book.objects.filter(bestseller=True)[:8]
    new_arrivals = Book.objects.filter(new_arrival=True)[:8]
    deals = Book.objects.filter(discount_percent__gt=0)[:8]
    return render(request,'library/index.html',{
        'categories':categories,'featured':featured,
        'bestsellers':bestsellers,'new_arrivals':new_arrivals,'deals':deals,
        'total_books':Book.objects.count(),'total_users':User.objects.count(),
    })

def register_view(request):
    if request.method == 'POST':
        u=request.POST.get('username','').strip(); e=request.POST.get('email','').strip()
        p=request.POST.get('password',''); c=request.POST.get('confirm_password','')
        fn=request.POST.get('first_name','').strip(); ln=request.POST.get('last_name','').strip()
        errors={}
        if not u: errors['username']='Username is required.'
        elif User.objects.filter(username=u).exists(): errors['username']='Username already taken.'
        if not e: errors['email']='Email is required.'
        elif User.objects.filter(email=e).exists(): errors['email']='Email already registered.'
        if len(p)<8: errors['password']='Password must be at least 8 characters.'
        if p!=c: errors['confirm_password']='Passwords do not match.'
        if errors: return render(request,'library/register.html',{'errors':errors,'data':request.POST})
        user=User.objects.create_user(username=u,email=e,password=p,first_name=fn,last_name=ln)
        UserProfile.objects.create(user=user)
        login(request,user); messages.success(request,'Account created!')
        return redirect('catalog')
    return render(request,'library/register.html')

def login_view(request):
    if request.method=='POST':
        user=authenticate(request,username=request.POST.get('username','').strip(),password=request.POST.get('password',''))
        if user: login(request,user); return redirect(request.GET.get('next','catalog'))
        return render(request,'library/login.html',{'error':'Invalid username or password.'})
    return render(request,'library/login.html')

def logout_view(request):
    logout(request); return redirect('home')

def catalog(request):
    books=Book.objects.select_related('category').all()
    categories=Category.objects.all()
    q=request.GET.get('q',''); cat_id=request.GET.get('category','')
    avail=request.GET.get('availability',''); sort=request.GET.get('sort','newest'); badge=request.GET.get('badge','')
    if q: books=books.filter(Q(title__icontains=q)|Q(author__icontains=q)|Q(publisher__icontains=q))
    if cat_id: books=books.filter(category_id=cat_id)
    if avail=='available': books=books.filter(available_copies__gt=0)
    if badge=='featured': books=books.filter(featured=True)
    elif badge=='bestseller': books=books.filter(bestseller=True)
    elif badge=='new': books=books.filter(new_arrival=True)
    elif badge=='discount': books=books.filter(discount_percent__gt=0)
    sorts={'newest':'-added_date','oldest':'added_date','price_asc':'price','price_desc':'-price','rating':'-rating','title':'title'}
    books=books.order_by(sorts.get(sort,'-added_date'))
    return render(request,'library/catalog.html',{
        'books':books,'categories':categories,'query':q,
        'selected_category':cat_id,'availability':avail,'sort':sort,'badge':badge,
    })

def book_detail(request, pk):
    book=get_object_or_404(Book,pk=pk)
    related=Book.objects.filter(category=book.category).exclude(pk=pk)[:4]
    already_borrowed=False; can_borrow=True
    if request.user.is_authenticated:
        already_borrowed=BorrowRecord.objects.filter(user=request.user,book=book,status__in=['borrowed','overdue']).exists()
        profile,_=UserProfile.objects.get_or_create(user=request.user)
        can_borrow=profile.can_borrow()
    return render(request,'library/book_detail.html',{
        'book':book,'already_borrowed':already_borrowed,'can_borrow':can_borrow,'related':related,
    })

@login_required
@require_POST
def borrow_book(request, pk):
    book = get_object_or_404(Book, pk=pk)
    profile, _ = UserProfile.objects.get_or_create(user=request.user)

    # كم نسخة يريد المستخدم
    try:
        data = json.loads(request.body)
        quantity = int(data.get('quantity', 1))
    except Exception:
        quantity = 1

    if quantity < 1:
        return JsonResponse({'success': False, 'message': 'Quantity must be at least 1.'})
    if quantity > 5:
        return JsonResponse({'success': False, 'message': 'Cannot borrow more than 5 copies at once.'})

    if book.available_copies < quantity:
        return JsonResponse({'success': False, 'message': f'Only {book.available_copies} copy(ies) available.'})

    if profile.active_borrows() + quantity > profile.max_borrow_limit:
        remaining = profile.max_borrow_limit - profile.active_borrows()
        return JsonResponse({'success': False, 'message': f'Limit exceeded. You can borrow {remaining} more.'})

    due_date = timezone.now() + timedelta(days=14)

    for _ in range(quantity):
        BorrowRecord.objects.create(
            user=request.user,
            book=book,
            due_date=due_date,
        )

    book.available_copies -= quantity
    book.save()

    return JsonResponse({'success': True, 'message': f'"{book.title}" x{quantity} borrowed! Due: {due_date.strftime("%b %d, %Y")}'})

@login_required
@require_POST
def return_book(request, record_id):
    r=get_object_or_404(BorrowRecord,pk=record_id,user=request.user)
    if r.status in ['borrowed','overdue']:
        r.status='returned'; r.return_date=timezone.now(); r.save()
        r.book.available_copies+=1; r.book.save()
        return JsonResponse({'success':True,'message':'Returned successfully!'})
    return JsonResponse({'success':False,'message':'Already returned.'})

@login_required
def my_books(request):
    records=BorrowRecord.objects.filter(user=request.user).select_related('book').order_by('-borrow_date')
    for r in records:
        if r.status=='borrowed' and timezone.now()>r.due_date: r.status='overdue'; r.save()
    return render(request,'library/my_books.html',{'records':records})

@login_required
def profile_view(request):
    profile,_=UserProfile.objects.get_or_create(user=request.user)
    if request.method=='POST':
        u=request.user; u.first_name=request.POST.get('first_name','').strip()
        u.last_name=request.POST.get('last_name','').strip(); u.email=request.POST.get('email','').strip(); u.save()
        profile.phone=request.POST.get('phone','').strip(); profile.address=request.POST.get('address','').strip(); profile.save()
        messages.success(request,'Profile updated!'); return redirect('profile')
    return render(request,'library/profile.html',{'profile':profile})
