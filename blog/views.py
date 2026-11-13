from django.contrib import messages
from django.db.models import Q
from django.shortcuts import get_object_or_404, render, redirect
from django.views.generic import DetailView, ListView

from .models import Category, Tag, Post

# Create your views here.
class IndexView(ListView):
    model = Post
    template_name = "blog/index.html"
    context_object_name = "post_list"
    paginate_by = 10

class CategoryView(IndexView):
    def get_queryset(self):
        cate = get_object_or_404(Category, pk=self.kwargs.get("pk"))
        return super().get_queryset().filter(category=cate)

class ArchiveView(IndexView):
    def get_queryset(self):
        year = self.kwargs.get("year")
        month = self.kwargs.get("month")
        return super().get_queryset().filter(created_time__year=year, created_time__month=month)

class TagView(IndexView):
    def get_queryset(self):
        t = get_object_or_404(Tag, pk=self.kwargs.get("pk"))
        return super().get_queryset().filter(tags=t)


class PostDetailView(DetailView):
    model = Post
    template_name = "blog/detail.html"
    context_object_name = "post"
    def get(self, request, *args, **kwargs):
        # 覆写 get 方法的目的是因为每当文章被访问一次，就得将文章阅读量 +1
        # get 方法返回的是一个 HttpResponse 实例
        # 之所以需要先调用父类的 get 方法，是因为只有当 get 方法被调用后，
        # 才有 self.object 属性，其值为 Post 模型实例，即被访问的文章 post
        response = super().get(request, *args, **kwargs)

        # 将文章阅读量 +1
        # 注意 self.object 的值就是被访问的文章 post

        self.object.increase_views()

        return response
    
def search(request):
    q = request.GET.get('q')
    if not q:
        error_msg = "请输入搜索关键词"
        messages.add_message(request,messages.ERROR, error_msg, extra_tags='danger')
        return redirect('blog:index')
    
    post_list = Post.objects.filter(Q(title__icontains=q) | Q(body__icontains=q))
    context = {'post_list':post_list}
    return render(request, 'blog/index.html', context)


# ---------------------------------------------------------------------------
#   Django REST framework 接口
# ---------------------------------------------------------------------------
from rest_framework import status,viewsets,mixins,serializers,permissions
from comments.serializers import CommentSerializer 

from .serializers import CategorySerializer,TagSerializer,UserSerializer,PostListSerializer,PostRetrieveSerializer
from .utils import UpdatedAtKeyBit
from .permissions import IsAuthenticatedOrCreateReadOnly
from .throttles import CommentPostThrottle
from .filters import PostFilter

from rest_framework.decorators import action,api_view
from rest_framework.response import Response
from rest_framework.serializers import DateField
from rest_framework.generics import ListAPIView
from rest_framework.pagination import PageNumberPagination,LimitOffsetPagination
from rest_framework.permissions import AllowAny
from rest_framework.throttling import AnonRateThrottle

from django_filters.rest_framework import DjangoFilterBackend

from rest_framework_extensions.cache.decorators import cache_response
from rest_framework_extensions.key_constructor.bits import (
    ListSqlQueryKeyBit,
    PaginationKeyBit,
    RetrieveSqlQueryKeyBit,
)
from rest_framework_extensions.key_constructor.constructors import DefaultKeyConstructor

from drf_spectacular.utils import extend_schema, extend_schema_view, inline_serializer

class PostPageNumberPagination(PageNumberPagination):
    page_size = 10                    # 默认每页 10 条
    page_size_query_param = 'page_size'   # 允许客户端用 ?page_size=3 覆盖
    max_page_size = 50                # 天花板：客户端最多要 50 条


class CommentUpdatedAtKeyBit(UpdatedAtKeyBit):
    key = 'comment_updated_at'

class PostUpdatedAtKeyBit(UpdatedAtKeyBit):
    key = 'post_updated_at'


class PostListKeyConstructor(DefaultKeyConstructor):
    list_sql = ListSqlQueryKeyBit()
    pagination = PaginationKeyBit()
    updated_at = PostUpdatedAtKeyBit()

class PostObjectKeyConstructor(DefaultKeyConstructor):
    retrieve_sql = RetrieveSqlQueryKeyBit()
    updated_at = PostUpdatedAtKeyBit()

class CommentListKeyConstructor(DefaultKeyConstructor):
    list_sql = ListSqlQueryKeyBit()
    pagination = PaginationKeyBit()
    updated_at = CommentUpdatedAtKeyBit()

# @api_view(http_method_names=["GET"])
# def index(request):
#     post_list = Post.objects.all().order_by('-created_time')
#     serializer = PostListSerializer(post_list, many=True)
#     return Response(serializer.data, status=status.HTTP_200_OK)

class IndexPostListAPIView(ListAPIView):
    serializer_class = PostListSerializer
    queryset = Post.objects.all()
    pagination_class = PageNumberPagination
    permission_classes = [AllowAny]

@extend_schema_view(
    list=extend_schema(
        tags=["文章"],
        summary="文章列表",
        description="分页获取文章列表，支持过滤",
    ),
    retrieve=extend_schema(
        tags=["文章"],
        summary="文章详情",
        description="获取指定文章的详情",
    ),
    list_archive_dates=extend_schema(
        tags=["归档"],
        summary="归档日期列表",
        description="返回年月字符串数组，时间倒序",
        # responses={200: [str]},
        responses={200: {"type": "array", "items": {"type": "string"}}},
    ),
    list_comments=extend_schema(
        tags=["评论"],
        summary="文章评论（查询/新增）",
        description="GET：获取文章下评论列表；POST：给当前文章新增评论",
        # 这个action同时支持GET、POST，spectacular会自动拆分两个operation
    )
)
class PostViewSet(mixins.ListModelMixin,
                  mixins.RetrieveModelMixin,
                  viewsets.GenericViewSet):
    """
    博客文章视图集
    list: 返回博客文章列表
    retrieve: 返回博客文章详情
    list_comments: 返回博客文章下的评论列表
    list_archive_dates: 返回博客文章归档日期列表
    """
    serializer_class = PostListSerializer
    queryset = Post.objects.all()
    # 通过 limit 和 offset 两个参数来控制请求的资源。
    # 例如通过发送 API 请求：/posts/?offset=20&limit=5，
    # 将获取文章资源列表第 20 篇后的 5 篇文章。
    # pagination_class = LimitOffsetPagination
    pagination_class = PostPageNumberPagination
    permission_classes = [AllowAny]
    serializer_class_table = {
        'list':PostListSerializer,
        'retrieve':PostRetrieveSerializer,
    }
    filter_backends = [DjangoFilterBackend]
    filterset_class = PostFilter

    def get_serializer_class(self):
        return self.serializer_class_table.get(
            self.action,super().get_serializer_class()
        )

    @cache_response(timeout=5 * 60, key_func=PostListKeyConstructor())
    def list(self, request, *args, **kwargs):
        return super().list(request, *args, **kwargs)
    
    @cache_response(timeout=5 * 60, key_func=PostObjectKeyConstructor())
    def retrieve(self, request, *args, **kwargs):
        return super().retrieve(request, *args, **kwargs)

    @action(
            methods=['GET'], 
            detail=False,   #动作面向 整个资源集合 ，URL 不带 pk。
            url_path='archive/dates',
            url_name='archive-date',
            filter_backends=[],
            pagination_class=None,
            
    )
    def list_archive_dates(self, request, *args, **kwargs):
        dates = Post.objects.dates("created_time", "month", order="DESC")
        date_field = DateField()
        data = [date_field.to_representation(date)[:7] for date in dates]
        return Response(data=data,status=status.HTTP_200_OK)


    # @cache_response(timeout=5 * 60, key_func=CommentListKeyConstructor())
    @action(
        methods=["GET", "POST"],
        detail=True,   #动作面向 单个资源 ，URL 必须带 pk。
        url_path="comments",
        url_name="comment",
        filter_backends=[],  
        pagination_class=LimitOffsetPagination,
        serializer_class=CommentSerializer,
    )
    def list_comments(self,request,*args,**kwargs):
        # 根据 URL 传入的参数值（文章 id）获取到博客文章记录
        post = self.get_object()
        if request.method == "POST":
            serializer = self.get_serializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            serializer.save(post=post)
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        
        # 获取文章下关联的全部评论
        queryset = post.comment_set.all().order_by('created_time')
        # 对评论列表进行分页，根据 URL 传入的参数获取指定页的评论    
        page = self.paginate_queryset(queryset)
        if page is not None:
            # 序列化评论
            serializer = self.get_serializer(page, many=True)
            # 返回分页后的评论列表
            return self.get_paginated_response(serializer.data)
        # 没有分页数据时，返回空列表
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)

    #Authorize测试
    @action(methods=['GET'], detail=False, url_path='mine', url_name='mine')
    def my_posts(self, request, *args, **kwargs):
        """返回当前登录用户发布的所有文章"""
        queryset = Post.objects.filter(author=request.user)
        page = self.paginate_queryset(queryset)
        serializer = self.get_serializer(page, many=True)
        return self.get_paginated_response(serializer.data)    
    
    def get_permissions(self):
        if self.action == "my_posts":
            return [permissions.IsAuthenticated()]
        if self.action =="list_comments":
            return [AllowAny()]
        return super().get_permissions()
 
    def get_throttles(self):
        if self.action == "list_comments":
            return [CommentPostThrottle()]
        return [AnonRateThrottle()] 
    


index = PostViewSet.as_view({'get':'list'})

class CategoryViewSet(mixins.ListModelMixin,viewsets.GenericViewSet):
    """
    博客文章分类视图集
    list: 返回博客文章分类列表
    """
    serializer_class = CategorySerializer
    pagination_class = None
    def get_queryset(self):
        return Category.objects.all().order_by('name')


class TagViewSet(mixins.ListModelMixin,viewsets.GenericViewSet):
    """
    博客文章标签视图集
    list: 返回博客文章标签列表
    """
    serializer_class = TagSerializer
    pagination_class = None
    def get_queryset(self):
        return Tag.objects.all().order_by('name')


class ApiVersionTestViewSet(viewsets.ViewSet):
    @extend_schema(
        summary="API 版本探针",
        description="用于测试版本路由。v1 会返回废弃警告，v2 返回正常信息。",
        tags=["版本测试"],
        responses=inline_serializer(
            name="VersionProbeResponse",
            fields={
                "version": serializers.CharField(),
                "warning": serializers.CharField(required=False),
            },
        ),
    )
    @action(
        methods=["GET"], 
        detail=False, 
        url_path="test", 
        url_name="test",
    )
    def test(self, request, *args, **kwargs):
        if request.version == "v1":
            return Response(
                data={
                    "version": request.version,
                    "warning": "该接口的 v1 版本已废弃，请尽快迁移至 v2 版本",
                }
            )
        return Response(data={"version": request.version})
