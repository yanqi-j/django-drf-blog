from rest_framework.throttling import SimpleRateThrottle,AnonRateThrottle

class CommentPostThrottle(SimpleRateThrottle):
    scope = 'comment_post'

    def get_cache_key(self, request, view):
        if request.method != 'POST':
            return None                              # 非 POST 不计数
        if request.user and request.user.is_authenticated:
            return None                              # 登录用户不限
        return self.cache_format % {
            'scope': self.scope,
            'ident': self.get_ident(request)
        }
