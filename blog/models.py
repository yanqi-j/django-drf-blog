from django.db import models
from django.contrib.auth.models import User
from django.urls import reverse
from django.utils import timezone
from django.utils.functional import cached_property
from django.utils.html import strip_tags
from django.utils.text import slugify
from markdown.extensions.toc import TocExtension

import markdown
# Create your models here.

def generate_rich_content(value):
    md = markdown.Markdown(
        extensions=[
            "markdown.extensions.extra",  #表格，删除线等
            "markdown.extensions.codehilite",  #代码高亮
            TocExtension(slugify=slugify),  #生成目录的关键
        ]
    )
    content = md.convert(value)
    toc = md.toc.strip()
    toc = toc.replace('<div class="toc">', '').replace('</div>', '').strip()
    return {"content": content, "toc": toc}


class Category(models.Model):
    name = models.CharField("分类名",max_length=100)
    class Meta:
        verbose_name = "分类"
        verbose_name_plural = verbose_name
    def __str__(self):
        return self.name


class Tag(models.Model):
    name = models.CharField("标签名",max_length=100)
    class Meta:
        verbose_name = "标签"
        verbose_name_plural = verbose_name
    def __str__(self):
        return self.name
    


class Post(models.Model):
    title = models.CharField("标题",max_length=70)
    body = models.TextField("正文")
    created_time = models.DateTimeField("创建时间",default=timezone.now)
    modified_time = models.DateTimeField("修改时间",auto_now=True)
    excerpt = models.CharField("摘要",max_length=200,blank=True)
    category = models.ForeignKey(Category,verbose_name="分类",on_delete=models.CASCADE)
    tags = models.ManyToManyField(Tag,verbose_name="标签",blank=True)
    author = models.ForeignKey(User,verbose_name="作者",on_delete=models.CASCADE)
    views = models.PositiveIntegerField(default=0,editable=False)
    
    class Meta:
        verbose_name = "文章"
        verbose_name_plural = verbose_name
        ordering = ["-created_time"]
    
    def __str__(self):
        return self.title
    
    def save(self, *args, **kwargs):
        self.modified_time = timezone.now()

        md = markdown.Markdown(extensions=["markdown.extensions.extra",
                                           "markdown.extensions.codehilite",
                                           ])
        # 先将 Markdown 文本渲染成 HTML 文本
        # strip_tags 去掉 HTML 文本的全部 HTML 标签
        # 从文本摘取前 54 个字符赋给 excerpt
        self.excerpt = strip_tags(md.convert(self.body))[:54]

        super().save(*args, **kwargs)

    # 上一篇（比当前文章更早 / 更旧）
    def get_prev_post(self):
        return Post.objects.filter(
            id__lt=self.id
        ).order_by('-id').first()

    # 下一篇（比当前文章更晚 / 更新）
    def get_next_post(self):
        return Post.objects.filter(
            id__gt=self.id
        ).order_by('id').first()

    
    def get_absolute_url(self):
        return reverse("blog:detail",kwargs={"pk": self.pk})
    
    def increase_views(self):
        self.views += 1
        self.save(update_fields=["views"])

    @property
    def toc(self):
        return self.rich_content.get("toc", "")
    
    # 成为一个类属性,调用的时候不需要后边加()
    # article.toc,article.body_html,是只读的,用户没办法修改
    @property  
    def body_html(self):
        return self.rich_content.get("content", "")
    
    @cached_property  #真正解析 Markdown，缓存一次
    def rich_content(self):
        return generate_rich_content(self.body)

from datetime import datetime
from django.core.cache import cache
from django.db.models.signals import post_delete, post_save

from django.conf import settings
from django.dispatch import receiver
# from rest_framework.authtoken.models import Token 

def change_post_updated_at(sender=None, instance=None, *args, **kwargs):
    cache.set("post_updated_at", datetime.utcnow())


# @receiver(post_save,sender=settings.AUTH_USER_MODEL)
# def create_auth_token(sender,instance=None,created=False,**kwargs):
#     if created:
#         Token.objects.get_or_create(user=instance)

post_save.connect(receiver=change_post_updated_at, sender=Post)
post_delete.connect(receiver=change_post_updated_at, sender=Post)
    