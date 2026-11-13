from blog.models import Post
from django.shortcuts import get_object_or_404, render, redirect
from django.views.decorators.http import require_POST

from blog.views import IsAuthenticatedOrCreateReadOnly
from .forms import CommentForm
from django.contrib import messages

from rest_framework import mixins,viewsets
from .serializers import CommentSerializer
from .models import Comment
# Create your views here.
@require_POST
def comment(request, post_pk):
    # 先获取被评论的文章，因为后面需要把评论和被评论的文章关联起来。
    # 这里我们使用了 Django 提供的一个快捷函数 get_object_or_404，
    # 这个函数的作用是当获取的文章（Post）存在时，则获取；否则返回 404 页面给用户。
    post = get_object_or_404(Post, pk=post_pk)
    comments = post.comment_set.filter(father__isnull=True)

    # django 将用户提交的数据封装在 request.POST 中，这是一个类字典对象。
    # 我们利用这些数据构造了 CommentForm 的实例，这样就生成了一个绑定了用户提交数据的表单。
    form = CommentForm(request.POST)
    parent_id = request.POST.get('parent_id')  # 先获取 parent_id

    if form.is_valid():
        # commit=False 的作用是仅仅利用表单的数据生成 Comment 模型类的实例，但还不保存评论数据到数据库。
        new_comment = form.save(commit=False)
        # 将评论和被评论的文章关联起来。
        new_comment.post = post

        if parent_id:
            new_comment.father_id = parent_id
            #最终将评论数据保存进数据库，调用模型实例的 save 方法
        new_comment.save()
        messages.add_message(request, messages.SUCCESS, '评论发表成功！', extra_tags='success')

        # 重定向到 post 的详情页，实际上当 redirect 函数接收一个模型的实例时，它会调用这个模型实例的 get_absolute_url 方法，
        # 然后重定向到 get_absolute_url 方法返回的 URL。
        return redirect(post)
 
    messages.add_message(request, messages.ERROR, '评论发表失败！请修改表单中的错误后重新提交。', extra_tags='danger')
    context = {
        'post': post,
        'comments': comments,
        'form': form,
    }
    return render(request, 'comments/preview.html', context=context)

from drf_spectacular.utils import extend_schema_view, extend_schema

@extend_schema_view(list=extend_schema(auth=[]))
class CommentViewSet(mixins.ListModelMixin,
                     viewsets.GenericViewSet):
    
    queryset = Comment.objects.all()
    serializer_class = CommentSerializer
    permission_classes = [IsAuthenticatedOrCreateReadOnly]




