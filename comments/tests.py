from django.contrib.auth.models import User
from django.core.cache import cache
from django.test import override_settings
from rest_framework import status
from rest_framework.test import APITestCase

from blog.models import Category, Post
from comments.models import Comment

# 定义内存缓存配置，覆盖项目原本的Redis缓存
LOCMEM_CACHE = {
    "default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}
}

# 覆盖全局CACHES配置，这个测试类全部用内存缓存
@override_settings(CACHES=LOCMEM_CACHE)
class CommentApiTest(APITestCase):
    """评论接口：创建、限流、认证豁免、写接口不缓存"""

    def setUp(self):
        # 每个测试方法执行【之前】自动运行
        cache.clear()  # ✅ 重点：清空缓存，防止上一条测试用例的限流计数残留，导致用例互相污染
        # 创建测试用户
        self.user = User.objects.create_user("tester", password="pass12345")
        # 创建测试分类
        self.category = Category.objects.create(name="测试分类")
        # 创建测试文章
        self.post = Post.objects.create(
            title="测试文章", body="正文", category=self.category, author=self.user
        )
        # 评论接口地址：给这篇文章提交评论
        self.url = f"/api/v1/posts/{self.post.pk}/comments/"
        # 提交评论的请求体
        self.payload = {"name": "访客", "email": "guest@example.com", "text": "第一条评论"}

    def test_create_comment(self):
        """测试：匿名访客可以正常创建评论，返回201，数据库新增评论记录"""
        resp = self.client.post(self.url, self.payload, format="json")
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED) # 断言状态码是201创建成功
        self.assertEqual(Comment.objects.count(), 1) # 断言数据库评论数量变成1
        self.assertEqual(Comment.objects.first().post, self.post) # 断言这条评论属于刚才创建的测试文章

    def test_anonymous_throttled_after_three(self):
        """测试：匿名访客限流规则：最多连续发3条，第4条触发限流，返回429 Too Many Requests"""
        # 循环发4次post请求，收集每次返回的状态码
        codes = [
            self.client.post(self.url, self.payload, format="json").status_code
            for _ in range(4)
        ]
        # 预期：前3次201，第4次429
        self.assertEqual(codes, [201, 201, 201, 429])

    def test_authenticated_user_not_throttled(self):
        """测试：登录认证用户不受这条限流规则限制，可以连续多发评论"""
        self.client.force_authenticate(self.user) # 强制把测试客户端登录成 tester 用户
        codes = [
            self.client.post(self.url, self.payload, format="json").status_code
            for _ in range(5)
        ]
        # 断言5次全部都是201，没有429限流
        self.assertTrue(all(code == 201 for code in codes), codes)

    def test_post_then_get_sees_new_comment(self):
        """测试：新增评论之后，GET获取评论列表接口，能读到刚新增的评论"""
        # 先提交一条评论
        self.assertEqual(
            self.client.post(self.url, self.payload, format="json").status_code, 201
        )
        # GET请求获取该文章的评论列表
        resp = self.client.get(self.url)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data["count"], 1) # 断言列表总数是1，说明新增数据能被查询出来
