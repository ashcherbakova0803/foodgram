from rest_framework.pagination import PageNumberPagination


class APIPagination(PageNumberPagination):
    page_size_query_param = 'limit'
    max_page_size = 20
