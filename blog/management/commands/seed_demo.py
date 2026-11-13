import random
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone
from faker import Faker

from blog.models import Category, Post, Tag
from comments.models import Comment

CATEGORIES = ["Python学习笔记", "工具资源", "生活日常", "Django项目", "Markdown测试"]
TAGS = ["django", "Python", "Docker", "Nginx", "Gunicorn"]

class Command(BaseCommand):
    help = "生成演示数据（分类/标签/文章/评论），不会删除用户账号"

    def add_arguments(self, parser):
        parser.add_argument("--fresh", action="store_true", help="先清空文章/评论/分类/标签")
        parser.add_argument("--posts", type=int, default=30, help="随机文章数量，默认 30")
        parser.add_argument("--author", default=None, help="作者用户名，默认取第一个超级用户")
        parser.add_argument("--seed", type=int, default=42, help="随机种子，保证结果可复现")

    @transaction.atomic
    def handle(self, *args, **options):
        random.seed(options["seed"])
        Faker.seed(options["seed"])
        fake = Faker("zh_CN")
        author = self._get_author(options["author"])

        if options["fresh"]:
            self.stdout.write("清空文章/评论/分类/标签...")
            Comment.objects.all().delete()
            Post.objects.all().delete()
            Category.objects.all().delete()
            Tag.objects.all().delete()

        categories = [Category.objects.get_or_create(name=n)[0] for n in CATEGORIES]
        tags = [Tag.objects.get_or_create(name=n)[0] for n in TAGS]
        self.stdout.write(f"分类 {len(categories)} 个，标签 {len(tags)} 个")

        # Markdown 示例文章（验证 toc / 代码高亮）
        md_path = settings.BASE_DIR / "scripts" / "md.sample"
        if md_path.exists():
            post, created = Post.objects.get_or_create(
                title="本地图书馆项目",
                defaults={
                    "body": md_path.read_text(encoding="utf-8"),
                    "author": author,
                    "category": categories[-1],
                },
            )
            if created:
                post.tags.set(tags[:2])
                self.stdout.write(f"创建 Markdown 示例：{post.title}")

        now = timezone.now()
        created_count = 0
        for _ in range(options["posts"]):
            title = fake.sentence().rstrip(".")
            if Post.objects.filter(title=title).exists():
                continue
            post = Post.objects.create(
                title=title,
                body="\n\n".join(fake.paragraphs(10)),
                created_time=fake.date_time_between(
                    start_date="-1y", end_date="now",
                    tzinfo=timezone.get_current_timezone(),
                ),
                category=random.choice(categories),
                author=author,
            )
            post.tags.set(random.sample(tags, k=2))
            created_count += 1

        # 给最近 10 篇文章生成评论
        comment_count = 0
        for post in Post.objects.order_by("-created_time")[:10]:
            for _ in range(random.randint(3, 14)):
                Comment.objects.create(
                    name=fake.name(),
                    email=fake.email(),
                    url=fake.uri(),
                    text=fake.paragraph(),
                    created_time=fake.date_time_between(
                        start_date=post.created_time, end_date=now,
                        tzinfo=timezone.get_current_timezone(),
                    ),
                    post=post,
                )
                comment_count += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"完成：文章 {created_count} 篇，评论 {comment_count} 条，作者 {author.username}"
            )
        )

    def _get_author(self, username):
        User = get_user_model()
        if username:
            try:
                return User.objects.get(username=username)
            except User.DoesNotExist:
                raise CommandError(f"用户 {username} 不存在")
        user = User.objects.filter(is_superuser=True).order_by("id").first()
        if not user:
            raise CommandError("没有超级用户，请先执行 python manage.py createsuperuser")
        return user