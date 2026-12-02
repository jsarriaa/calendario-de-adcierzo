"""Las preguntas del cuestionario. Cada respuesta se convierte en el regalo de un día.

Cada pregunta tiene:
  key     nombre del campo del formulario (y de la foto opcional: f_<key>)
  day     día en un calendario de 24
  prio    importancia si el calendario tiene menos días (1 = imprescindible)
  type    tipo de regalo que genera
  title   título del regalo
  q       la pregunta ({name} se sustituye por su nombre)
  help    ejemplo o aclaración
  extra   campos adicionales (song, number, riddle)
  photo   si admite una foto
"""

SPECIAL = {"song", "number", "riddle"}


def P(key, day, prio, type, title, q, help="", extra=None, photo=True):
    return {"key": key, "day": day, "prio": prio, "type": type, "title": title, "q": q, "help": help,
            "extra": extra, "photo": photo and type not in ("cancion", "numero")}


PAREJA = [
    P("story", 1, 1, "carta", "El día que empezó todo", "¿Cómo empezó todo?",
      "Cómo os conocisteis, qué pasó, qué pensaste."),
    P("first", 2, 9, "carta", "Lo primero que pensé de ti", "¿Qué fue lo primero que pensaste de {name}?"),
    P("number", 3, 6, "numero", "Un número secreto", "Un número secreto",
      "Una pregunta que se conteste del 1 al 10. {name} apuesta y luego ve tu número.", extra="number"),
    P("song", 4, 4, "cancion", "Nuestra canción", "Vuestra canción", "Enlace de YouTube o Spotify y, si quieres, por qué.", extra="song"),
    P("love", 5, 3, "carta", "Una cosa que me encanta de ti", "¿Qué es lo que más te gusta de {name}?"),
    P("pending", 6, 7, "rasca", "Un plan que tenemos pendiente", "Un plan que tenéis pendiente",
      "Se convierte en un vale para rascar. Ej.: «ver la nieve en Asturias»."),
    P("voucher", 7, 2, "vale", "Un vale", "Un vale que quieras regalarle", "Ej.: «desayuno en la cama un domingo»."),
    P("detail", 8, 11, "carta", "Ese detalle tuyo", "Un detalle pequeño de {name} que te derrite",
      "Cómo se ríe, una manía, algo que hace sin darse cuenta."),
    P("mission1", 9, 8, "mision", "Misión del día", "Algo que te gustaría que {name} te mandara hoy",
      "Una foto, una respuesta, un audio contado por escrito… Ej.: «una foto de lo que estés comiendo»."),
    P("riddle", 10, 5, "acertijo", "Acertijo", "Un acertijo sobre vosotros",
      "Algo que solo sepáis los dos.", extra="riddle"),
    P("laugh", 11, 10, "carta", "El día que más nos reímos", "El día que más os reísteis juntos"),
    P("treat", 12, 12, "rasca", "Un capricho para ti", "Un capricho que le encante",
      "Se convierte en un vale para rascar. Ej.: «churros con chocolate»."),
    P("question", 13, 13, "mision", "Una pregunta para ti", "Una pregunta que siempre has querido hacerle",
      "{name} te contestará desde el calendario."),
    P("place", 14, 14, "foto", "Nuestro sitio", "Una foto de vuestro sitio", "Un bar, un banco, un mirador… y por qué es vuestro."),
    P("secret", 15, 15, "carta", "Un secreto", "Algo que nunca le hayas contado"),
    P("thanks", 16, 16, "carta", "Gracias", "Algo por lo que quieras darle las gracias"),
    P("trip", 17, 17, "carta", "Nuestro mejor viaje", "El mejor viaje o escapada que habéis hecho juntos"),
    P("words", 18, 18, "test", "¿Cuánto me conoces?", "¿Cuál es mi comida favorita?",
      "Pregunta tipo test: escribe las respuestas, marca la buena y, si quieres, pon una imagen en cada una."),
    P("sunday", 19, 19, "rasca", "Un domingo perfecto", "Cómo sería vuestro domingo perfecto",
      "Se convierte en un vale para rascar."),
    P("dream", 20, 20, "carta", "Un sueño juntos", "Un sueño que tenéis juntos"),
    P("mission2", 21, 21, "mision", "Reto del día", "Un reto para {name}", "Ej.: «mándame una foto de cuando eras pequeña»."),
    P("promise", 22, 22, "vale", "Una promesa", "Una promesa para el año que viene"),
    P("eve", 23, 23, "carta", "Mañana es el día", "Lo que quieres decirle la víspera del último día"),
]

AMISTAD = [
    P("story", 1, 1, "carta", "Cómo empezó todo", "¿Cómo os conocisteis?"),
    P("first", 2, 9, "carta", "Lo primero que pensé de ti", "¿Qué pensaste de {name} la primera vez?"),
    P("number", 3, 6, "numero", "Un número secreto", "Un número secreto",
      "Una pregunta que se conteste del 1 al 10. {name} apuesta y luego ve tu número.", extra="number"),
    P("song", 4, 4, "cancion", "Nuestra canción", "Una canción que os represente", "Enlace de YouTube o Spotify.", extra="song"),
    P("love", 5, 3, "carta", "Lo que más me gusta de ti", "¿Qué es lo que más te gusta de {name}?"),
    P("pending", 6, 7, "rasca", "Un plan pendiente", "Un plan que tenéis pendiente", "Se convierte en un vale para rascar."),
    P("voucher", 7, 2, "vale", "Un vale", "Un vale que quieras regalarle", "Ej.: «un café a mi cuenta cuando quieras»."),
    P("detail", 8, 11, "carta", "Tu superpoder", "¿En qué es {name} el mejor del mundo?"),
    P("mission1", 9, 8, "mision", "Misión del día", "Algo que te gustaría que {name} te mandara hoy"),
    P("riddle", 10, 5, "acertijo", "Acertijo", "Un acertijo sobre vosotros", extra="riddle"),
    P("laugh", 11, 10, "carta", "La anécdota de siempre", "La anécdota que siempre contáis"),
    P("treat", 12, 12, "rasca", "Un capricho", "Un capricho que le encante", "Se convierte en un vale para rascar."),
    P("question", 13, 13, "mision", "Una pregunta para ti", "Una pregunta que siempre has querido hacerle"),
    P("place", 14, 14, "carta", "Nuestro sitio", "Vuestro sitio de siempre"),
    P("secret", 15, 15, "carta", "Un secreto", "Algo que nunca le hayas contado"),
    P("thanks", 16, 16, "carta", "Gracias", "Algo por lo que quieras darle las gracias"),
    P("trip", 17, 17, "carta", "Nuestro mejor plan", "El mejor plan o viaje que habéis hecho juntos"),
    P("words", 18, 18, "carta", "Nuestra frase", "Una frase o broma que solo entendéis vosotros"),
    P("sunday", 19, 19, "rasca", "Un día perfecto", "Cómo sería vuestro día perfecto juntos", "Se convierte en un vale para rascar."),
    P("dream", 20, 20, "carta", "Lo que te deseo", "Algo que le deseas para el año que viene"),
    P("mission2", 21, 21, "mision", "Reto del día", "Un reto para {name}"),
    P("promise", 22, 22, "vale", "Una promesa", "Una promesa para el año que viene"),
    P("eve", 23, 23, "carta", "Antes del final", "Lo que quieres decirle la víspera del último día"),
]

FAMILIA = [
    P("story", 1, 1, "carta", "Un recuerdo de pequeño", "Tu primer recuerdo con {name}"),
    P("first", 2, 9, "carta", "A qué huele casa", "¿A qué te huele casa? ¿Qué te recuerda a {name}?"),
    P("number", 3, 6, "numero", "Un número secreto", "Un número secreto",
      "Una pregunta que se conteste del 1 al 10. {name} apuesta y luego ve tu número.", extra="number"),
    P("song", 4, 4, "cancion", "La canción de casa", "La canción de casa", "Enlace de YouTube o Spotify.", extra="song"),
    P("love", 5, 3, "carta", "Lo que heredé de ti", "Algo que has heredado o aprendido de {name}"),
    P("pending", 6, 7, "rasca", "Un plan pendiente", "Un plan que tenéis pendiente", "Se convierte en un vale para rascar."),
    P("voucher", 7, 2, "vale", "Un vale", "Un vale que quieras regalarle", "Ej.: «una comida juntos, invito yo»."),
    P("detail", 8, 11, "carta", "La receta que nadie hace igual", "Una comida o receta de {name} que nadie hace igual"),
    P("mission1", 9, 8, "mision", "Misión del día", "Algo que te gustaría que {name} te mandara hoy",
      "Ej.: «una foto antigua tuya»."),
    P("riddle", 10, 5, "acertijo", "Acertijo", "Un acertijo de la familia", extra="riddle"),
    P("laugh", 11, 10, "carta", "La anécdota familiar", "La anécdota familiar que siempre se cuenta"),
    P("treat", 12, 12, "rasca", "Un capricho", "Un capricho que le encante", "Se convierte en un vale para rascar."),
    P("question", 13, 13, "mision", "Una pregunta pendiente", "Una pregunta que siempre has querido hacerle"),
    P("place", 14, 14, "carta", "Nuestro lugar", "Un lugar que asocias con {name}"),
    P("secret", 15, 15, "carta", "Un secreto", "Algo que nunca le hayas contado"),
    P("thanks", 16, 16, "carta", "Gracias", "Algo por lo que quieras darle las gracias"),
    P("trip", 17, 17, "carta", "Unas vacaciones", "Unas vacaciones o un viaje en familia que recuerdes"),
    P("words", 18, 18, "carta", "Lo que siempre dice", "Una frase que {name} siempre dice"),
    P("sunday", 19, 19, "rasca", "Un día juntos", "Un plan que os encantaría hacer juntos", "Se convierte en un vale para rascar."),
    P("dream", 20, 20, "carta", "Lo que te deseo", "Algo que le deseas para el año que viene"),
    P("mission2", 21, 21, "mision", "Reto del día", "Un reto para {name}"),
    P("promise", 22, 22, "vale", "Una promesa", "Una promesa para el año que viene"),
    P("eve", 23, 23, "carta", "Antes del final", "Lo que quieres decirle la víspera del último día"),
]

PROMPTS = {"pareja": PAREJA, "amistad": AMISTAD, "familia": FAMILIA}


def for_relation(relation: str) -> list[dict]:
    return PROMPTS.get(relation, PAREJA)


def pick(relation: str, num_days: int) -> list[tuple[int, dict]]:
    """Qué pregunta va en cada día (todos menos el último, que es el gran final)."""
    prompts = for_relation(relation)
    n = max(0, num_days - 1)
    chosen = sorted(sorted(prompts, key=lambda p: p["prio"])[:n], key=lambda p: p["day"])
    # Con más de 24 días se añaden ideas de carta que no estén ya en el plan
    used = {p["q"] for p in chosen}
    spare = [(t, q) for t, q in IDEAS["carta"] if q not in used]
    i = 0
    while len(chosen) < n:
        t, q = spare[i] if i < len(spare) else ("Otra cosa que quiero decirte", f"Otra cosa que quieras decirle ({i + 1})")
        chosen.append(P(f"more{i + 1}", 24 + i, 99, "carta", t, q))
        i += 1
    return list(enumerate(chosen, start=1))


# Tipos que se pueden elegir en el cuestionario (el resto, desde el editor)
QUIZ_TYPES = ["carta", "foto", "puzzle", "video", "cancion", "vale", "rasca", "mision", "test", "numero", "acertijo"]

# Banco de ideas para el botón «Otra idea». En test, número, acertijo y misión la idea es la pregunta que verá.
IDEAS = {
    "carta": [
        ("Lo que más me gusta de ti", "¿Qué es lo que más te gusta de {name}?"),
        ("El día que más nos reímos", "El día que más os reísteis juntos"),
        ("Un secreto", "Algo que nunca le hayas contado"),
        ("Gracias", "Algo por lo que quieras darle las gracias"),
        ("Un sueño juntos", "Un sueño que tenéis juntos"),
        ("Cuando no estás", "¿Qué es lo que más echas de menos cuando no estáis juntos?"),
        ("Lo que he aprendido de ti", "Algo que has aprendido de {name}"),
        ("Si pudiera volver atrás", "Un momento juntos que volverías a vivir"),
        ("Mi momento del año", "Tu momento favorito con {name} este año"),
        ("Nuestras palabras", "Un mote, una broma o una frase que solo entendéis vosotros, y su historia"),
    ],
    "foto": [
        ("Nuestra primera foto", "La primera foto que tenéis juntos"),
        ("Una foto que me encanta", "Una foto de {name} que te encanta"),
        ("Antes y ahora", "Una foto antigua vuestra"),
        ("Un lugar especial", "Una foto de un sitio importante para vosotros"),
    ],
    "puzzle": [("¿Lo reconoces?", "Una foto de un sitio o un momento que tenga que reconocer")],
    "video": [
        ("Un vídeo para ti", "Un vídeo vuestro o uno que le haga reír (enlace de YouTube)"),
        ("Esto me recuerda a ti", "Un vídeo que te recuerde a {name}"),
    ],
    "cancion": [
        ("Nuestra canción", "Vuestra canción"),
        ("La canción de este año", "La canción que más habéis escuchado este año"),
        ("Para bailar en la cocina", "Una canción para bailar juntos en casa"),
    ],
    "vale": [
        ("Un vale", "Un vale que quieras regalarle"),
        ("Una promesa", "Una promesa para el año que viene"),
        ("Sin quejas", "Algo que normalmente te da pereza y esta vez harás sin rechistar"),
    ],
    "rasca": [
        ("Un capricho", "Un capricho que le encante"),
        ("Un plan pendiente", "Un plan que tenéis pendiente"),
        ("Una escapada", "Una escapada que te gustaría hacer con {name}"),
    ],
    "mision": [
        ("Misión del día", "Mándame una foto de lo que estés haciendo ahora mismo"),
        ("Una pregunta para ti", "¿Cuál es tu recuerdo favorito de este año?"),
        ("Reto del día", "Mándame una foto tuya de cuando eras pequeño/a"),
        ("Tu turno", "Cuéntame algo que nunca me hayas contado"),
    ],
    "test": [
        ("¿Cuánto me conoces?", "¿Cuál es mi comida favorita?"),
        ("¿Te acuerdas?", "¿Dónde fue nuestra primera cita?"),
        ("¿Te acuerdas?", "¿Qué llevaba puesto el día que nos conocimos?"),
        ("Test sorpresa", "¿Cuál de estos sitios me haría más ilusión visitar contigo?"),
        ("¿Quién lo dijo?", "¿Quién de los dos dice siempre esta frase?"),
        ("Adivina la foto", "¿Dónde está hecha esta foto?"),
    ],
    "numero": [
        ("Un número secreto", "Del 1 al 10, ¿cuánto me haces reír?"),
        ("Un número secreto", "Del 1 al 10, ¿cuánto echo de menos tus abrazos?"),
        ("Un número secreto", "Del 1 al 10, ¿cuánto me gusta que me cocines?"),
    ],
    "acertijo": [
        ("Acertijo", "¿Dónde fue nuestra primera cita?"),
        ("Acertijo", "¿Cómo se llamaba el primer sitio al que fuimos de viaje?"),
    ],
}
