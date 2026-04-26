from django.db.models import Sum
import hmac
import hashlib
from django.http import HttpResponse
import razorpay
from django.conf import settings
from django.shortcuts import redirect,render
from .models import Payment
from django.contrib.auth.decorators import login_required

@login_required
def dashboard(request):
    total = Payment.objects.filter(user=request.user, status="Success").aggregate(Sum('amount'))['amount__sum'] or 0
    return render(request, "dashboard.html", {"total": total})

def payment_history(request):
    payments = Payment.objects.filter(user=request.user).order_by('-created_at')
    return render(request, "history.html", {"payments": payments})

def verify_payment(request):
    payment_id = request.GET.get('payment_id')
    order_id = request.GET.get('order_id')
    signature = request.GET.get('signature')

    generated_signature = hmac.new(
        bytes(settings.RAZORPAY_KEY_SECRET, 'utf-8'),
        bytes(order_id + "|" + payment_id, 'utf-8'),
        hashlib.sha256
    ).hexdigest()

    payment = Payment.objects.get(razorpay_order_id=order_id)

    if generated_signature == signature:
        payment.razorpay_payment_id = payment_id
        payment.razorpay_signature = signature
        payment.status = "Success"
        payment.save()

        return render(request, "success.html")

    else:
        payment.status = "Failed"
        payment.save()
        return render(request, "failure.html")

def dashboard(request):
    return render(request, "dashboard.html")

def create_order(request):
    if request.method == "POST":
        amount = int(request.POST['amount']) * 100  # convert to paise

        client = razorpay.Client(auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET))

        payment = client.order.create({
            "amount": amount,
            "currency": "INR",
            "payment_capture": 1
        })

        # Save in DB
        Payment.objects.create(
            user=request.user,
            amount=amount,
            razorpay_order_id=payment['id']
        )

        return render(request, "payment.html", {
            "payment": payment,
            "amount": amount,
            "key": settings.RAZORPAY_KEY_ID
        })