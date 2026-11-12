from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Load tariff and reference price data from version-controlled files (D4)."

    def handle(self, *args, **options):
        from recovery.services import load_tariff
        from scoring.services import load_reference_prices

        tariffs = load_tariff()
        prices = load_reference_prices()
        self.stdout.write(self.style.SUCCESS(
            f"Loaded {tariffs} tariff(s) and reference price file (rows created/updated: {prices})."
        ))
