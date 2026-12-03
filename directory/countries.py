from urllib.parse import urlsplit


COUNTRY_NAMES = {
    'AF': 'افغانستان',
    'AU': 'استرالیا',
    'AT': 'اتریش',
    'AZ': 'جمهوری آذربایجان',
    'BH': 'بحرین',
    'BD': 'بنگلادش',
    'BE': 'بلژیک',
    'BR': 'برزیل',
    'CA': 'کانادا',
    'CN': 'چین',
    'DK': 'دانمارک',
    'EG': 'مصر',
    'FI': 'فنلاند',
    'FR': 'فرانسه',
    'DE': 'آلمان',
    'IN': 'هند',
    'ID': 'اندونزی',
    'IQ': 'عراق',
    'IR': 'ایران',
    'IL': 'اسرائیل',
    'IT': 'ایتالیا',
    'JP': 'ژاپن',
    'JO': 'اردن',
    'KW': 'کویت',
    'LB': 'لبنان',
    'MY': 'مالزی',
    'MX': 'مکزیک',
    'NL': 'هلند',
    'NZ': 'نیوزیلند',
    'NG': 'نیجریه',
    'NO': 'نروژ',
    'OM': 'عمان',
    'PK': 'پاکستان',
    'PS': 'فلسطین',
    'PH': 'فیلیپین',
    'PL': 'لهستان',
    'PT': 'پرتغال',
    'QA': 'قطر',
    'RU': 'روسیه',
    'SA': 'عربستان سعودی',
    'SG': 'سنگاپور',
    'ZA': 'آفریقای جنوبی',
    'KR': 'کرهٔ جنوبی',
    'ES': 'اسپانیا',
    'SE': 'سوئد',
    'CH': 'سوئیس',
    'SY': 'سوریه',
    'TW': 'تایوان',
    'TH': 'تایلند',
    'TR': 'ترکیه',
    'UA': 'اوکراین',
    'AE': 'امارات متحدهٔ عربی',
    'GB': 'بریتانیا',
    'US': 'ایالات متحدهٔ آمریکا',
    'VN': 'ویتنام',
    'YE': 'یمن',
}

COUNTRY_CHOICES = tuple(
    sorted((code, name) for code, name in COUNTRY_NAMES.items())
)

COUNTRY_TLD_MAP = {
    'uk': 'GB',
}
COUNTRY_TLD_MAP.update({code.lower(): code for code in COUNTRY_NAMES})


def country_flag_emoji(country_code):
    if country_code not in COUNTRY_NAMES:
        return ''
    return ''.join(
        chr(0x1F1E6 + ord(letter) - ord('A'))
        for letter in country_code
    )


def suggest_country_code(url):
    try:
        hostname = urlsplit(url).hostname or ''
    except ValueError:
        return ''
    top_level_domain = hostname.rsplit('.', 1)[-1].lower()
    return COUNTRY_TLD_MAP.get(top_level_domain, '')


