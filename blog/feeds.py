from django.contrib.syndication.views import Feed
from django.utils.html import strip_tags
from .models import Post

class AllPostRssFeed(Feed):
    # 显示在聚合阅读器上的标题
    title = "MyDjango-blog"
    # 通过聚合阅读器跳转到网站的地址
    link = "/"
    # 显示在聚合阅读器上的描述信息
    description = "MyDjango-blog 文章"

    # 需要显示的内容条目
    def items(self):
        return Post.objects.all().order_by("-created_time")
    
    # 聚合器中显示的内容条目的标题
    def item_title(self, item):
        return "[%s] %s" % (item.category, item.title)
    
    # 聚合器中显示的内容条目的描述
    def item_description(self, item):
        return strip_tags(item.body_html)

    