from django.utils import translation
from django.conf import settings
class InterfaceLanguageMiddleware:
    def __init__(self, get_response): self.get_response = get_response
    def __call__(self, request):
        lang = request.COOKIES.get(settings.LANGUAGE_COOKIE_NAME, request.session.get('fast_language', 'kk'))
        lang = 'ru' if lang == 'ru' else 'kk'
        request.session['fast_language'] = lang
        with translation.override(lang):
            request.LANGUAGE_CODE = lang
            response = self.get_response(request)
            response.headers['Content-Language'] = lang
            return response
