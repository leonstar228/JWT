from django.core.management.base import BaseCommand
from django.db import transaction

from project.models import Category, Dish, Table


class Command(BaseCommand):
    help = "Додати приклади страв і столиків без зміни наявних даних"

    @transaction.atomic
    def handle(self, *args, **options):
        categories = {}
        for name, description in [
            ("Піца", "Неаполітанська піца на тонкому тісті"),
            ("Паста", "Італійська паста з домашніми соусами"),
            ("Салати", "Свіжі овочі, зелень і сезонні заправки"),
            ("Десерти", "Традиційні італійські солодощі"),
        ]:
            categories[name], _ = Category.objects.get_or_create(
                name=name, defaults={"description": description}
            )

        for name, category, price, description in [
            ("Піца Маргарита", "Піца", 245, "Томати, моцарела, свіжий базилік"),
            ("Паста Карбонара", "Паста", 285, "Спагеті, гуанчале, жовток, пармезан"),
            ("Цезар з куркою", "Салати", 235, "Куряче філе, ромен, грінки, пармезан"),
            ("Тірамісу", "Десерти", 165, "Маскарпоне, савоярді, еспресо, какао"),
            ("Піца Пепероні", "Піца", 280, "Гостра салямі, моцарела, томатний соус"),
            ("Тальятеле з креветками", "Паста", 325, "Креветки, чері, часник, петрушка"),
            ("Капрезе", "Салати", 195, "Томати, моцарела, базилік, оливкова олія"),
            ("Панакота", "Десерти", 145, "Вершки, ваніль, малиновий соус"),
            ("Чотири сири", "Піца", 295, "Моцарела, горгонзола, пармезан, рикота"),
        ]:
            Dish.objects.get_or_create(name=name, category=categories[category],
                                       defaults={"price": price, "description": description})

        for number, seats in enumerate([2, 2, 4, 4, 6, 8], start=1):
            Table.objects.get_or_create(number=number, defaults={
                "seats": seats, "is_available": number != 3,
            })
        self.stdout.write(self.style.SUCCESS("Меню та столики готові."))
