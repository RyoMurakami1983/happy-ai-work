def label(product: str, shelf: int | None) -> str:
    return f"{product} / {shelf or '未設定'}"
