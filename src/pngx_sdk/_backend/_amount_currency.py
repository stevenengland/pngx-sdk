"""Which currency an amount of money has."""

import re

# Paperless-ngx stores an amount as text, such as EUR12.50 or 12.50.
_CURRENCY = re.compile("[A-Z]{3}")


def currency_of(amount: str) -> str:
    """Return the currency code an amount starts with.

    Args:
        amount: An amount as it is written or stored.

    Returns:
        The code, or an empty text for an amount without one.
    """
    found = _CURRENCY.match(amount)
    return found.group() if found else ""
