from django.db import models
from django.utils import timezone
# Create your models here.

class Comment(models.Model):
    name = models.CharField('名字', max_length=50)
    email = models.EmailField('邮箱')
    url = models.URLField('网址', blank=True)
    text = models.TextField('内容')
    created_time = models.DateTimeField('创建时间', default=timezone.now)
    post = models.ForeignKey('blog.Post', verbose_name='文章', on_delete=models.CASCADE)
    father = models.ForeignKey('self', null=True, blank=True, on_delete=models.CASCADE, related_name='replies')

    class Meta:
        
        verbose_name = '评论'
        verbose_name_plural = verbose_name
        ordering = ['-created_time']

    def __str__(self):
        #return '{}: {}'.format(self.name, self.text[:20])
        return f"{self.name}: {self.text[:20]}"
    
from django.db.models.signals import post_save, post_delete
from django.core.cache import cache
from datetime import datetime

def change_comment_updated_at(sender=None, instance=None, *args, **kwargs):
    cache.set("comment_updated_at", datetime.utcnow())

post_save.connect(receiver=change_comment_updated_at, sender=Comment)
post_delete.connect(receiver=change_comment_updated_at, sender=Comment)