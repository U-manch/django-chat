from django.urls import path
from . import views

urlpatterns = [
    path('', views.index, name='index'),
    path('register/', views.register, name='register'),
    path('mark-read/<slug:slug>/', views.mark_read, name='mark_read'),
    path('create-room/', views.create_room, name='create_room'),
    path('search/', views.search, name='search'),
    path('upload/<slug:slug>/', views.upload_file, name='upload_file'),
    path('delete-room/<slug:slug>/', views.delete_room, name='delete_room'), 
    path('profile/', views.profile, name='profile_own'),         
    path('profile/<str:username>/', views.profile, name='profile'),
    path('profile-update/', views.update_profile, name='update_profile'),
    path('dashboard/', views.dashboard, name='dashboard'),
    path('dms/', views.dm_list, name='dm_list'),          
    path('dm/<str:username>/', views.dm, name='dm'),
    path('<slug:slug>/', views.room, name='room'),
]