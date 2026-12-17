"""상품 목록 표의 회원가 칸에 쓰는 템플릿 필터.

    {% load member %}
    {{ product.price|member_price:member_tier|won }}
"""

from django import template
from django.conf import settings

register = template.Library()


@register.filter
def discount_rate(tier):
    """회원 등급의 할인율(%). 할인율 설정을 읽는 곳은 여기 한 곳이다."""
    return settings.MEMBER_DISCOUNT_RATES[tier]


@register.filter
def member_price(price, tier):
    """정가와 회원 등급으로 회원가(원)를 계산한다. 모든 화면이 이 함수를 쓴다."""
    rate = discount_rate(tier)
    if not rate:
        return price  # 할인이 없으면 정가 그대로
    discounted = price * (100 - rate) // 100
    return discounted - discounted % 10  # 10원 미만 버림
