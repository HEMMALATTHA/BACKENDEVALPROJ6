from django.shortcuts import render

# Create your views here.
from django.shortcuts import render, redirect, get_object_or_404
from .models import Product, Category, Order, OrderItem
from django.contrib.auth.decorators import login_required
from django.conf import settings
import razorpay
from django.http import HttpResponse
from reportlab.pdfgen import canvas
import io

client = razorpay.Client(auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET))

def home(request):
    categories = Category.objects.all()
    products = Product.objects.all()
    return render(request, 'shop/home.html', {'categories': categories, 'products': products})

def category_products(request, slug):
    category = get_object_or_404(Category, slug=slug)
    products = Product.objects.filter(category=category)
    return render(request, 'shop/category.html', {'category': category, 'products': products})

@login_required
def add_to_cart(request, pk):
    product = get_object_or_404(Product, pk=pk)
    order, created = Order.objects.get_or_create(user=request.user, is_paid=False)
    item, created = OrderItem.objects.get_or_create(order=order, product=product)
    item.quantity += 1
    item.save()
    order.total_amount = sum([i.product.price * i.quantity for i in order.orderitem_set.all()])
    order.save()
    return redirect('cart')

@login_required
def cart_view(request):
    order = Order.objects.filter(user=request.user, is_paid=False).first()
    return render(request, 'shop/cart.html', {'order': order})

@login_required
def checkout(request):
    order = Order.objects.filter(user=request.user, is_paid=False).first()
    if request.method == 'POST':
        # Create Razorpay order
        razorpay_order = client.order.create(dict(amount=int(order.total_amount*100), currency='INR', payment_capture='1'))
        order.razorpay_order_id = razorpay_order['id']
        order.save()
        return render(request, 'shop/payment.html', {'order': order, 'razorpay_order': razorpay_order, 'key_id': settings.RAZORPAY_KEY_ID})
    return render(request, 'shop/checkout.html', {'order': order})

@login_required
def payment_success(request, order_id):
    order = get_object_or_404(Order, pk=order_id)
    order.is_paid = True
    order.save()
    return redirect('invoice', order_id=order.id)

@login_required
def invoice(request, order_id):
    order = get_object_or_404(Order, pk=order_id)
    buffer = io.BytesIO()
    p = canvas.Canvas(buffer)
    p.setFont("Helvetica-Bold", 16)
    p.drawString(200, 800, f"Invoice - Order #{order.id}")
    p.setFont("Helvetica", 12)
    y = 750
    for item in order.orderitem_set.all():
        p.drawString(50, y, f"{item.product.name} x {item.quantity} - ₹{item.product.price*item.quantity}")
        y -= 20
    p.drawString(50, y-20, f"Total: ₹{order.total_amount}")
    p.showPage()
    p.save()
    buffer.seek(0)
    return HttpResponse(buffer, content_type='application/pdf')
@login_required
def remove_from_cart(request, pk):
    order = Order.objects.filter(user=request.user, is_paid=False).first()
    if order:
        item = OrderItem.objects.filter(order=order, product_id=pk).first()
        if item:
            item.delete()
            # Update total_amount after removal
            order.total_amount = sum([i.product.price * i.quantity for i in order.orderitem_set.all()])
            order.save()
    return redirect('cart')
