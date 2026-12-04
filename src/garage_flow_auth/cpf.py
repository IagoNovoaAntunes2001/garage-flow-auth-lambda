"""Strict Brazilian CPF validation for the public authentication contract."""


def is_valid_cpf(document: object) -> bool:
    """Return True only for an unmasked, checksum-valid 11-digit CPF string."""
    if not isinstance(document, str) or len(document) != 11 or not document.isascii() or not document.isdigit():
        return False
    if document == document[0] * 11:
        return False
    digits = [int(char) for char in document]
    return _check_digit(digits[:9]) == digits[9] and _check_digit(digits[:10]) == digits[10]


def _check_digit(prefix: list[int]) -> int:
    weight = len(prefix) + 1
    total = sum(digit * (weight - index) for index, digit in enumerate(prefix))
    digit = 11 - (total % 11)
    return 0 if digit >= 10 else digit
