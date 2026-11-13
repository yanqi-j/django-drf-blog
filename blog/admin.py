from django.contrib import admin
from .models import Post, Category, Tag
# Register your models here.

class PostAdmin(admin.ModelAdmin):
    list_display = ['title','created_time','modified_time','views','category','author']
    fields = ['title','body','excerpt','category','tags']
    # 多对多字段必须单独写，左右双栏选择器，不加:下拉多选框
    filter_horizontal = ['tags']
    list_filter = ['category', 'created_time']
    # 优化查询性能，外键预加载，减少 SQL 查询次数
    list_select_related = ['category', 'author']
    
    def save_model(self, request, obj, form, change):
        # 把作者设置为 当前登录的管理员
        obj.author = request.user
         # 调用父类方法，真正保存
        super().save_model(request, obj, form, change)

admin.site.register(Post,PostAdmin)
admin.site.register(Category)
admin.site.register(Tag)