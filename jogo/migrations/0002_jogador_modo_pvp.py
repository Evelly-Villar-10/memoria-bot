import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("jogo", "0001_initial"),
    ]

    operations = [
        migrations.CreateModel(
            name="Jogador",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("nome", models.CharField(max_length=20)),
                ("chave", models.CharField(max_length=20, unique=True)),
                ("criado_em", models.DateTimeField(auto_now_add=True)),
            ],
        ),
        migrations.AddField(
            model_name="partida",
            name="modo",
            field=models.CharField(
                choices=[("bot", "Contra o bot"), ("pvp", "Pessoa contra pessoa")],
                default="bot", max_length=5,
            ),
        ),
        migrations.AddField(
            model_name="partida",
            name="jogador",
            field=models.ForeignKey(
                blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL,
                related_name="partidas", to="jogo.jogador",
            ),
        ),
        migrations.AddField(
            model_name="partida",
            name="jogador2",
            field=models.ForeignKey(
                blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL,
                related_name="partidas_como_jogador2", to="jogo.jogador",
            ),
        ),
    ]
