from django.urls import path

from . import views


urlpatterns = [
    path("", views.lobby, name="lobby"),

    path("service-worker.js", views.service_worker, name="service_worker"),

    path("api/entrar/", views.entrar_view, name="entrar"),
    path("api/sair/", views.sair_view, name="sair"),
    path("api/salas/criar/", views.criar_sala_view, name="criar_sala"),
    path("api/salas/entrar/", views.entrar_sala_view, name="entrar_sala"),
    path("api/salas/<int:partida_id>/estado/", views.estado_sala_view, name="estado_sala"),
    path("api/salas/<int:partida_id>/virar/", views.virar_carta_sala_view, name="virar_sala"),
    path("api/partidas/atual/", views.atual_view, name="partida_atual"),

    path(
        "api/partidas/",
        views.criar_partida_view,
        name="criar_partida",
    ),

    path(
        "api/partidas/<int:partida_id>/virar/",
        views.virar_carta_view,
        name="virar_carta",
    ),

    path(
        "api/partidas/<int:partida_id>/estado/",
        views.estado_partida_view,
        name="estado_partida",
    ),
]