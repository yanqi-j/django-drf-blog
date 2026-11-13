from django.contrib.auth.models import User
from django.core.cache import cache
from django.test import override_settings
from rest_framework import status
from rest_framework.test import APITestCase
from blog.models import Category, Post

# 内存缓存配置，测试专用，全部缓存数据存在测试进程内存，测试结束全部销毁
LOCMEM_CACHE = {
    "default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}
}

# 给整个测试类覆盖缓存配置，不使用项目Redis
@override_settings(CACHES=LOCMEM_CACHE)
class PostApiTest(APITestCase):
    """文章列表 / 详情 / 归档 / 权限 / 缓存失效"""
    def setUp(self):
        # 每个 test_* 测试方法执行前自动执行；清空缓存，避免上一个用例缓存残留干扰结果
        cache.clear()
        # 创建测试作者用户，账号author，密码pass12345
        self.user = User.objects.create_user("author", password="pass12345")
        # 创建测试分类
        self.category = Category.objects.create(name="测试分类")
        # 创建一篇测试文章，body是Markdown文本
        self.post = Post.objects.create(
            title="测试文章",
            body="# 标题\n\n正文内容",
            category=self.category,
            author=self.user,
        )

    def test_list_shape(self):
        """测试文章列表接口：返回状态码、总数量、返回字段结构是否正确"""
        # GET 请求文章列表接口
        resp = self.client.get("/api/v1/posts/")
        # 断言接口返回200成功
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        # 断言分页count总数等于1（setUp创建了1篇文章）
        self.assertEqual(resp.data["count"], 1)
        # 取出分页结果列表第一条文章
        first = resp.data["results"][0]
        # set()集合，断言返回的json字段集合必须包含这些key，不能多、不能少
        self.assertEqual(
            set(first),
            {"id", "title", "created_time", "excerpt", "category", "author", "views"},
        )

    def test_detail_renders_markdown(self):
        """测试文章详情接口：Markdown被正确渲染成HTML，返回TOC目录字段"""
        # GET 请求文章详情，访问刚才创建文章的pk
        resp = self.client.get(f"/api/v1/posts/{self.post.pk}/")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        # 断言返回的body_html里面包含<h1>标签，# 标题被解析为h1
        self.assertIn("<h1", resp.data["body_html"])
        # 断言返回数据中存在toc（Markdown目录）字段
        self.assertIn("toc", resp.data)

    def test_archive_dates(self):
        """测试归档日期接口：返回年月格式字符串 例如 "2026‑11" """
        resp = self.client.get("/api/v1/posts/archive/dates/")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        # 断言返回数组长度为1，只有一条文章对应的年月
        self.assertEqual(len(resp.data), 1)
        # 正则匹配：^\d{4}-\d{2}$  4位数字-2位数字，校验格式 yyyy‑MM
        self.assertRegex(resp.data[0], r"^\d{4}-\d{2}$")

    def test_mine_requires_auth(self):
        """测试 /mine/我的文章接口：未登录访问，返回401未认证或者403禁止访问"""
        resp = self.client.get("/api/v1/posts/mine/")
        # 状态码属于(401,403)其中一个就通过
        self.assertIn(resp.status_code, (401, 403))

    def test_mine_returns_only_own_posts(self):
        """登录后访问mine接口：只能看到自己写的文章，看不到别人写的"""
        # 创建另一个用户 other
        other = User.objects.create_user("other", password="pass12345")
        # other 用户创建一篇属于他的文章
        Post.objects.create(
            title="别人的文章", body="x", category=self.category, author=other
        )
        # 测试客户端模拟登录 self.user（author账号）
        self.client.force_authenticate(self.user)
        resp = self.client.get("/api/v1/posts/mine/")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        # count=1，证明只能看到自己那一篇，看不到other用户文章
        self.assertEqual(resp.data["count"], 1)

    def test_cache_invalidated_after_new_post(self):
        """测试缓存失效：新增文章后，列表缓存自动刷新，列表count数量+1"""
        # 第一次请求，拿到缓存里的文章总数
        before = self.client.get("/api/v1/posts/").data["count"]
        # 代码直接创建新文章（不走接口，直接操作ORM）
        Post.objects.create(
            title="新文章", body="y", category=self.category, author=self.user
        )
        # 再次请求列表接口
        after = self.client.get("/api/v1/posts/").data["count"]
        # 断言新的数量 = 旧数量+1，证明新增数据后缓存被清理，读到最新数据，没有用旧缓存
        self.assertEqual(after, before + 1)

    def test_swagger_requires_admin(self):
        """测试Swagger接口文档：普通用户不能访问，需要管理员，返回403禁止访问"""
        resp = self.client.get("/api/schema/swagger-ui/")
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)


class JwtFlowTest(APITestCase):
    """JWT：签发 → 黑名单 → refresh 失效"""
    def setUp(self):
        # 每个测试方法执行前，创建jwtuser测试账号
        self.user = User.objects.create_user("jwtuser", password="pass12345")

    def test_blacklist_invalidates_refresh(self):
        """完整JWT登出流程测试：获取token → access访问受保护接口 → refresh加入黑名单登出 → refresh令牌作废不能刷新"""
        # 请求token接口，传入账号密码，获取access、refresh令牌
        resp = self.client.post(
            "/api/token/",
            {"username": "jwtuser", "password": "pass12345"},
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        # 解包拿到两个令牌
        access, refresh = resp.data["access"], resp.data["refresh"]

        # 使用 access token 请求需要登录的 /mine 接口，验证access令牌有效
        resp = self.client.get(
            "/api/v1/posts/mine/", HTTP_AUTHORIZATION=f"Bearer {access}"
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)

        # 调用登出接口：把refresh令牌提交到黑名单，实现登出
        resp = self.client.post(
            "/api/token/blacklist/", {"refresh": refresh}, format="json"
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)

        # 使用已经加入黑名单的refresh，尝试刷新获取新access，预期返回401，令牌已经失效
        resp = self.client.post(
            "/api/token/refresh/", {"refresh": refresh}, format="json"
        )
        self.assertEqual(resp.status_code, status.HTTP_401_UNAUTHORIZED)