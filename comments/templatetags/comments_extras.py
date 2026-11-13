from django import template
from ..forms import CommentForm
from ..models import Comment

register = template.Library()

@register.inclusion_tag('comments/inclusions/_form.html', takes_context=True)
def show_comment_form(context, post, form=None):
    if form is None:
        form = CommentForm()
    return {
        'form': form,
        'post': post,
        }

@register.inclusion_tag('comments/inclusions/_list.html', takes_context=True)
def show_comments(context, post):
    comment_list = post.comment_set.filter(father=None).order_by('-created_time')
    comment_count = comment_list.count()
    #comment_count = post.comment_set.count()  # 总数包含回复

    return {
        'post': post,
        'comment_count': comment_count,
        'comment_list': comment_list,   
    }

# 新增：获取一条评论的所有回复
@register.simple_tag
def get_comment_replies(comment):
    return comment.replies.all().order_by('created_time')