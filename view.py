from datetime import date
from decimal import Decimal, InvalidOperation


class View:
    @staticmethod
    def message(text):
        print(text)

    def menu(self, title, options):
        print(f"\n{title}")
        for key, label in options.items():
            print(f"  {key} — {label}")
        return self.read("Вибір", lambda value: value if value in options else self.invalid())

    def read(self, label, parse, default=None):
        while True:
            hint = f" [{default}]" if default is not None else ""
            value = input(f"{label}{hint}: ").strip()
            if not value and default is not None:
                return default
            try:
                return parse(value)
            except (ValueError, InvalidOperation):
                print("Некоректне значення. Спробуйте ще раз.")

    @staticmethod
    def invalid():
        raise ValueError

    def text(self, label, default=None):
        return self.read(label, lambda value: value if value and "\0" not in value else self.invalid(),
                         default)

    def integer(self, label, low=-2147483648, high=2147483647, default=None):
        def parse(value):
            number = int(value)
            if not low <= number <= high:
                raise ValueError
            return number
        return self.read(label, parse, default)

    def quantity(self, label, default=None):
        def parse(value):
            number = Decimal(value.replace(",", "."))
            if not number.is_finite() or not Decimal("0.01") <= number <= Decimal("9999999.99"):
                raise ValueError
            if number != number.quantize(Decimal("0.01")):
                raise ValueError
            return number
        return self.read(label, parse, default)

    def date(self, label, default=None):
        def parse(value):
            result = date.fromisoformat(value)
            if result.isoformat() != value:
                raise ValueError
            return result
        return self.read(f"{label} (РРРР-ММ-ДД)", parse, default)

    def boolean(self, label, default=None):
        answers = {"так": True, "true": True, "1": True,
                   "ні": False, "false": False, "0": False}
        return self.read(f"{label} (так/ні)", lambda value: self._choice(value, answers), default)

    def _choice(self, value, answers):
        normalized = value.casefold()
        if normalized not in answers:
            raise ValueError
        return answers[normalized]

    @staticmethod
    def row(row):
        print(" | ".join(f"{key}: {value}" for key, value in row.items()))

    @staticmethod
    def rows(rows):
        if not rows:
            print("Записів немає.")
            return

        def shorten(value):
            text = " ".join(str(value).splitlines())
            return text if len(text) <= 31 else text[:30] + "…"

        headers = list(rows[0])
        values = [[shorten(value) for value in row.values()] for row in rows]
        widths = [max(map(len, column)) for column in zip(headers, *values)]
        print(" | ".join(text.ljust(width) for text, width in zip(headers, widths)))
        print("-+-".join("-" * width for width in widths))
        for row in values:
            print(" | ".join(text.ljust(width) for text, width in zip(row, widths)))
