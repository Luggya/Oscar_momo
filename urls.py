
from django.urls import path
from .views import MoMoStartView, MoMoWaitView

app_name="oscar_momo"
urlpatterns = [
    path("start/", MoMoStartView.as_view(), name="momo-start"),
    path("wait/", MoMoWaitView.as_view(), name="momo-wait"),
]