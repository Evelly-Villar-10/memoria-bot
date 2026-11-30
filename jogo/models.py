from django.db import models


class Jogador(models.Model):
    """Identificação simples: só o nome (sem senha)."""

    nome = models.CharField(max_length=20)
    # Nome em minúsculas, para "Ana" e "ana" serem o mesmo jogador.
    chave = models.CharField(max_length=20, unique=True)
    criado_em = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.nome


class Partida(models.Model):
    MODOS = [("bot", "Contra o bot"), ("pvp", "Pessoa contra pessoa")]

    sessao = models.CharField(max_length=40, db_index=True)
    # Quem está jogando (None = jogador anônimo, identificado só pela sessão).
    jogador = models.ForeignKey(
        Jogador, null=True, blank=True,
        on_delete=models.SET_NULL, related_name="partidas",
    )
    # Segunda pessoa, só no modo "pvp".
    jogador2 = models.ForeignKey(
        Jogador, null=True, blank=True,
        on_delete=models.SET_NULL, related_name="partidas_como_jogador2",
    )
    codigo_sala = models.CharField(max_length=8, unique=True, null=True, blank=True)
    modo = models.CharField(max_length=5, choices=MODOS, default="bot")
    dificuldade = models.CharField(max_length=10, default="medio")
    estado = models.JSONField(default=dict)
    status = models.CharField(max_length=10, default="jogando")
    resultado = models.CharField(max_length=10, blank=True)
    pares_jogador = models.PositiveSmallIntegerField(default=0)
    pares_bot = models.PositiveSmallIntegerField(default=0)
    jogadas = models.PositiveSmallIntegerField(default=0)
    criada_em = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Partida {self.pk} ({self.modo}, {self.dificuldade}, {self.status})"
