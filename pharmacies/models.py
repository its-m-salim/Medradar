from django.core.validators import (
    MaxValueValidator,
    MinLengthValidator,
    MinValueValidator,
    RegexValidator,
)
from django.db import models
from accounts.models import User



class City(models.Model):
    name = models.CharField(max_length=100, unique=True)
    class Meta:
        ordering = ["name"]
    def __str__(self):
        return self.name




class Pharmacy(models.Model):
    owner = models.OneToOneField(User, on_delete = models.CASCADE, related_name="pharmacy",
        limit_choices_to={
            "groups__name": "pharmacist"
        }                          
    )

    name = models.CharField(max_length=150, validators=[MinLengthValidator(3)])
    city = models.ForeignKey(City, on_delete= models.PROTECT, related_name="pharmacies")
    address = models.CharField(max_length=250)
    phone = models.CharField(
        max_length=13,
        validators=[
            RegexValidator(
                regex=r"^\+992\d{9}$",
                message="Введите телефон в формате +992XXXXXXXXX",
            )
        ],
    )
    working_hours = models.CharField(max_length=100)
    is_verified = models.BooleanField(default=False)
    about = models.TextField(blank=True, null=True)
    logo = models.ImageField(upload_to='pharmacy_logos/', blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    latitude = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        null=True,
        blank=True,
        validators=[MinValueValidator(-90), MaxValueValidator(90)],
    )
    longitude = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        null=True,
        blank=True,
        validators=[MinValueValidator(-180), MaxValueValidator(180)],
    )
    def __str__(self):
        return self.name

    class Meta:
        permissions = [
            ("verify_pharmacy", "Can verify pharmacies"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(latitude__isnull=True, longitude__isnull=True)
                    | models.Q(latitude__isnull=False, longitude__isnull=False)
                ),
                name="pharmacy_coordinates_set_together",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(latitude__isnull=True)
                    | models.Q(latitude__gte=-90, latitude__lte=90)
                ),
                name="pharmacy_latitude_in_range",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(longitude__isnull=True)
                    | models.Q(longitude__gte=-180, longitude__lte=180)
                ),
                name="pharmacy_longitude_in_range",
            ),
        ]


class Medicine(models.Model):
    FORMS = [
        ("tablet", "Таблетки"),
        ("capsule", "Капсулы"),
        ("syrup", "Сироп"),
        ("drops", "Капли"),
        ("ointment", "Мазь"),
        ("injection", "Инъекции"),
        ("other", "Другое"),
    ]
    name = models.CharField(max_length=150)
    active_substance = models.CharField(max_length=200)
    form = models.CharField(max_length=20, choices=FORMS)
    dosage = models.CharField(max_length=50, blank=True)
    manufacturer = models.CharField(max_length = 100, blank = True)
    needs_prescription = models.BooleanField(default = False)
    image = models.ImageField(upload_to = "medicines/", blank = True, null = True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields= ['name', 'form', 'dosage'],
                name = "unique_medicine_name_form_dosage"
            )
        ]

    def __str__(self):
        return f'{self.name} {self.dosage}'


class Stock(models.Model):
    pharmacy = models.ForeignKey(Pharmacy, on_delete = models.CASCADE, related_name='stocks')
    medicine = models.ForeignKey(Medicine, on_delete = models.PROTECT, related_name="stocks")
    price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[
            MinValueValidator(0.01),
            MaxValueValidator(1000000),
        ],
    )
    quantity = models.PositiveIntegerField(
        default=0,
        validators=[MaxValueValidator(100000)],
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["medicine__name"]
        constraints = [
            models.UniqueConstraint(
                fields=["pharmacy", "medicine"],
                name="unique_medicine_in_pharmacy"
            ),
            models.CheckConstraint(
                condition=models.Q(price__gt=0, price__lte=1000000),
                name="stock_price_in_range",
            ),
            models.CheckConstraint(
                condition=models.Q(quantity__gte=0, quantity__lte=100000),
                name="stock_quantity_in_range",
            ),
        ]
        permissions = [
            ("refresh_stock", "Can refresh stock information"),
        ]

    def __str__(self):
        return f'{self.medicine} - {self.pharmacy}'
