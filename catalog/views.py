"""본사 화면: 홈과 상품 목록. 상품 상세·회원 등급·장바구니·주문 화면은 shop_views.py에 있다."""

from django.db.models import Count, IntegerField, OuterRef, Prefetch, Q, Subquery, Sum
from django.db.models.functions import Coalesce
from django.shortcuts import get_object_or_404, render

from .models import Category, Ingredient, Product, Review, Stock, Store


def category_nav():
    """종류 필터에 보여 줄 종류와 판매 중인 상품 수(쿼리 1번)."""
    return Category.objects.annotate(active_count=Count("products", filter=Q(products__is_active=True))).order_by(
        "display_order"
    )


def home(request):
    context = {
        "product_count": Product.objects.filter(is_active=True).count(),
        "store_count": Store.objects.count(),
        "open_store_count": Store.objects.filter(is_open=True).count(),
        "review_count": Review.objects.count(),
        "categories": category_nav(),
    }
    return render(request, "catalog/home.html", context)


def _product_subquery_value(queryset, expression):
    """상품 하나에 대한 집계 값을 서브쿼리로 구한다. 행이 없으면 NULL이 나온다."""
    return Subquery(
        queryset.filter(product=OuterRef("pk")).order_by().values("product").annotate(value=expression).values("value"),
        output_field=IntegerField(),
    )


def _with_list_values(products):
    """목록 줄마다 필요한 값을 상품 수와 무관한 쿼리로 함께 읽는다.

    재고와 리뷰를 한 JOIN으로 합하면 서로의 행 수만큼 부풀므로 각각 따로 서브쿼리로 구한다.
    규칙 계산(R3 「외 N개」 · R5 반올림)은 모델 속성이 이 값으로 그대로 한다.
    """
    open_stocks = Stock.objects.filter(store__is_open=True)
    visible_reviews = Review.objects.filter(is_hidden=False)
    return products.select_related("category").prefetch_related(
        Prefetch("ingredients", queryset=Ingredient.objects.order_by("name"), to_attr="sorted_ingredients")
    ).annotate(
        open_stock_total=Coalesce(_product_subquery_value(open_stocks, Sum("quantity")), 0),
        visible_review_total=Coalesce(_product_subquery_value(visible_reviews, Sum("rating")), 0),
        visible_review_count=Coalesce(_product_subquery_value(visible_reviews, Count("id")), 0),
    )


def product_list(request):
    """본사 상품 목록. ?category=<slug>로 종류를 고른다. 판매 중지 상품은 보여 주지 않는다(R1)."""
    products = Product.objects.filter(is_active=True).order_by("category__display_order", "name")
    products = _with_list_values(products)
    selected = None
    slug = request.GET.get("category")
    if slug:
        selected = get_object_or_404(Category, slug=slug)
        products = products.filter(category=selected)
    context = {
        "products": products,
        "categories": category_nav(),
        "selected": selected,
    }
    return render(request, "catalog/product_list.html", context)
