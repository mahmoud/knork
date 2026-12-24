from django.db import models


class Customer(models.Model):
    name = models.CharField(max_length=80)

class Address(models.Model):
    name = models.CharField(max_length=80)

class Product(models.Model):
    name = models.CharField(max_length=80)

class Category(models.Model):
    name = models.CharField(max_length=80)

class Order(models.Model):
    name = models.CharField(max_length=80)

class OrderLine(models.Model):
    name = models.CharField(max_length=80)

class Cart(models.Model):
    name = models.CharField(max_length=80)

class CartLine(models.Model):
    name = models.CharField(max_length=80)

class Payment(models.Model):
    name = models.CharField(max_length=80)

class Refund(models.Model):
    name = models.CharField(max_length=80)

class Shipment(models.Model):
    name = models.CharField(max_length=80)

class Review(models.Model):
    name = models.CharField(max_length=80)
