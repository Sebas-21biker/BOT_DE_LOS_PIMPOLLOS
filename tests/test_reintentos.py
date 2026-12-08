"""Envío a Telegram con reintentos: un corte de red no debe perder los avisos de correos del banco."""

import pytest
from telegram.error import BadRequest, NetworkError, TimedOut

from bot import comun


class BotQueFalla:
    def __init__(self, errores):
        self.errores = list(errores)
        self.enviados = []

    async def send_message(self, chat_id, texto, **kwargs):
        if self.errores:
            raise self.errores.pop(0)
        self.enviados.append((chat_id, texto, kwargs))
        return "ok"


@pytest.fixture(autouse=True)
def sin_esperas(monkeypatch):
    esperas = []

    async def dormir(segundos):
        esperas.append(segundos)

    monkeypatch.setattr(comun.asyncio, "sleep", dormir)
    return esperas


async def test_reintenta_si_falla_la_red(sin_esperas):
    bot = BotQueFalla([NetworkError("httpx.ConnectError: "), TimedOut()])
    assert await comun.enviar_con_reintentos(bot, 1, "hola", parse_mode="HTML") == "ok"
    assert bot.enviados == [(1, "hola", {"parse_mode": "HTML"})]
    assert sin_esperas == [5, 30]


async def test_se_rinde_despues_de_todos_los_intentos(sin_esperas):
    bot = BotQueFalla([NetworkError("caído")] * (len(comun.ESPERAS_REINTENTO) + 1))
    with pytest.raises(NetworkError):
        await comun.enviar_con_reintentos(bot, 1, "hola")
    assert sin_esperas == list(comun.ESPERAS_REINTENTO)


async def test_bad_request_no_se_reintenta(sin_esperas):
    bot = BotQueFalla([BadRequest("Can't parse entities")])
    with pytest.raises(BadRequest):
        await comun.enviar_con_reintentos(bot, 1, "<b>roto")
    assert sin_esperas == []
