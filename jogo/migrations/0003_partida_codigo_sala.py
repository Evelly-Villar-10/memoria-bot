from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("jogo", "0002_jogador_modo_pvp")]
    operations = [migrations.AddField(
        model_name="partida", name="codigo_sala",
        field=models.CharField(blank=True, max_length=8, null=True, unique=True),
    )]
