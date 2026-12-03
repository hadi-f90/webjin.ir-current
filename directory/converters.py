class PersianSlugConverter:
    regex = r"[^/]+"

    def to_python(self, value):
        return value

    def to_url(self, value):
        return str(value)
