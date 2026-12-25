"""Pruebas offline: mocks únicamente; nunca contactan Gemini, Edge TTS ni YouTube."""
import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from zoneinfo import ZoneInfo

import cache_local
import calendario
import gemini
import investigar
import autopiloto
import motor_cinematic
import fabrica
import subir_youtube
import media_tools
import revisar_calidad
import crear_video


class FakeAPIError(Exception):
    def __init__(self, code, headers=None):
        super().__init__(f"HTTP {code}")
        self.code = code
        self.response = SimpleNamespace(headers=headers or {})


class PipelineSafetyTests(unittest.TestCase):
    def setUp(self):
        gemini.llamadas = 0  # el tope GEMINI_TOPE_VIDEO es por video: cada prueba empieza de cero

    def test_ffmpeg_locator_prefers_configured_existing_install(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "ffmpeg.exe").write_bytes(b"fake")
            (folder / "ffprobe.exe").write_bytes(b"fake")
            with patch.dict("os.environ", {"ALESSANDRO_FFMPEG_BIN": tmp}), \
                 patch.object(media_tools.shutil, "which", return_value=None):
                self.assertEqual(Path(media_tools.binario("ffmpeg")), folder / "ffmpeg.exe")
                self.assertEqual(Path(media_tools.binario("ffprobe")), folder / "ffprobe.exe")

    def test_documentary_config_and_cache_schema_reject_old_short_form(self):
        self.assertEqual(crear_video.CONFIG["largo"]["dur"], (600.0, 720.0))
        self.assertEqual(crear_video.CONFIG["largo"]["palabras"], (1320, 1680))
        self.assertEqual(crear_video.CONFIG["largo"]["tope"], 780.0)
        self.assertEqual([c["clave"] for c in crear_video.CAPITULOS["largo"]],
                         ["planteamiento", "obstaculo", "solucion", "impacto", "practico"])
        self.assertIn("guion_schema\": 12", Path(crear_video.__file__).read_text(encoding="utf-8"))
        self.assertEqual(revisar_calidad.MIN_DOCUMENTAL_SECONDS, 600.0)

    def test_too_short_script_from_free_fallback_is_used_but_not_cached(self):
        textos = {
            "planteamiento": "El enigma abre una pregunta clara sobre el tema central.",
            "obstaculo": "La trampa esconde el coste detrás de una idea sencilla.",
            "solucion": "El mecanismo explica el giro con un hecho verificado.",
            "impacto": "El efecto cambió la forma de decidir de mucha gente.",
            "practico": "Prueba a revisar tus supuestos antes de decidir cada paso.",
        }
        relato = {f: textos[f] for f in crear_video.FASES_GUION["largo"]}
        corto = json.dumps({"titulo": "T", "ganchos": ["Gancho breve."], "relato": relato, "visuales": []})
        inv = {"tema": "Prueba", "hechos": [], "arco": {}}
        with patch.object(crear_video, "generar", return_value=(corto, [], "openrouter:x")), \
             patch.object(crear_video.cache_local, "leer", return_value={"narracion": "dos palabras"}), \
             patch.object(crear_video.cache_local, "guardar") as guardar:
            g = crear_video.escribir_guion(inv, "largo")
            self.assertEqual(g["titulo"], "T")
            self.assertEqual(len(g["capitulos"]), 5)
            guardar.assert_not_called()

    def test_guion_structure_flags_truncated_closure_and_missing_chapters(self):
        g = crear_video.componer({}, "¿Quién decidio por ti?", [
            "Crees que eliges libremente cada día sin notar la presión del entorno.",
            "Pero la costumbre repite caminos antes de que tú los evalúes.",
            "Un experimento mostró cómo el grupo cambia la respuesta de alguien.",
            "Eso explica por qué tantas decisiones se parecen sin haberlas comparado.",
            "La decisión cambia cuando el grupo entra y",
        ], crear_video.CAPITULOS["largo"])
        problemas = crear_video.problemas_estructura(g, "largo")
        self.assertTrue(any("frase" in p and "mitad" in p for p in problemas))
        self.assertTrue(any("capítulo" in p and "demasiado breve" in p for p in problemas))
        self.assertTrue(any("accionable" in p for p in problemas))
        sin_capitulos = dict(g, capitulos=[])
        self.assertTrue(any("faltan capítulos" in p for p in crear_video.problemas_estructura(sin_capitulos, "largo")))
        self.assertIn("colgada", crear_video.cierre_incompleto("El canal se inauguró tras décadas de obras y."))

    def test_guion_structure_accepts_complete_hook_chapters_and_actionable_closure(self):
        cap = [{**c, "min_palabras": 5} for c in crear_video.CAPITULOS["largo"]]
        textos = [
            "La ciudad entera dependía de un canal que parecía imposible de construir.",
            "Cada intento terminaba en inundaciones, deudas y discusiones interminables.",
            "En 1914 los ingenieros abrieron las compuertas y el nivel del agua bajo.",
            "El comercio se reordenó y la región dejó de temer a las crecidas.",
            "Prueba a revisar tus supuestos antes de comprometerte con un plan grande.",
        ]
        especificacion = [{**c, "texto": t, "palabras": len(t.split())} for c, t in zip(cap, textos)]
        g = crear_video.componer({}, "¿Quién se atrevió a domar el mar?", textos, cap)
        self.assertEqual(crear_video.problemas_estructura(g, "largo"), [])
        self.assertEqual(len(g["capitulos"]), 5)
        g_gancho_largo = crear_video.componer(
            {}, "Esta introducción larguísima no plantea ningún choque intelectual ni dilema ni abre una pregunta útil.", textos, cap)
        self.assertTrue(any("gancho" in p for p in crear_video.problemas_estructura(g_gancho_largo, "largo")))

    def test_reajustar_discards_truncated_chapter(self):
        cap = [{**c, "min_palabras": 5} for c in crear_video.CAPITULOS["largo"]]
        textos = [
            "La ciudad entera dependía de un canal que parecía imposible de construir.",
            "Cada intento terminaba en inundaciones, deudas y discusiones interminables.",
            "En 1914 los ingenieros abrieron las compuertas y el nivel del agua bajo.",
            "El comercio se reordenó y la región dejó de temer a las crecidas.",
            "Prueba a revisar tus supuestos antes de comprometerte con un plan grande.",
        ]
        g = crear_video.componer({"visuales": []}, "¿Quién se atrevió a domar el mar?", textos, cap)
        j = {"relato": {**{c["clave"]: t for c, t in zip(cap, textos[:-1])},
                        "practico": "Prueba a revisar tus supuestos antes de comprometerte y"}}
        with patch.object(crear_video, "generar", return_value=(json.dumps(j), [], "modelo-x")):
            self.assertFalse(crear_video.reajustar(g, {"hechos": []}, 200, "largo"))
        self.assertIn("plan grande.", g["narracion"])

    def test_long_audit_rejects_short_sample_and_handles_scene_continuity(self):
        with tempfile.TemporaryDirectory() as tmp:
            video = Path(tmp) / "test_largo.mp4"
            video.write_bytes(b"offline test")
            plan = [{"ini": 0, "fin": 78, "escenario": f"s{i}",
                     "focos": [{"clave": f"idea{i}"}],
                     "frases": [{"palabras": [{"w": "uno"}]}]} for i in range(4)]
            # Continuous intervals in this short example exercise the former NameError.
            for i, scene in enumerate(plan):
                scene["ini"], scene["fin"] = i * 19.5, (i + 1) * 19.5
            video.with_name(video.stem + "_plan.json").write_text(json.dumps(plan), encoding="utf-8")
            metadata = {"modo": "largo", "titulo": "Documental de validación local",
                        "descripcion": "ALESSANDRO · prueba de calidad local sin publicación.",
                        "narracion": "Una frase breve para validar la auditoría.", "escenario": "red"}
            info = {"streams": [
                {"codec_type": "video", "width": 1920, "height": 1080, "codec_name": "h264", "avg_frame_rate": "60/1"},
                {"codec_type": "audio", "codec_name": "aac", "duration": "78"}],
                "format": {"duration": "78"}}
            with patch.object(revisar_calidad, "ffprobe_info", return_value=info), \
                 patch.object(revisar_calidad, "medir_lufs", return_value=(-14.0, -1.5)), \
                 patch.object(revisar_calidad, "_decodificar_completo", return_value=(True, "")):
                result = revisar_calidad.auditar(video, metadata)
            self.assertFalse(result["aprobado"])
            self.assertTrue(any("Duracion" in error for error in result["errores"]))
            self.assertTrue(any("ContinuidadVisual" in check for check in result["checks"]))

    def test_long_audit_approves_ten_minute_video_with_chapters(self):
        with tempfile.TemporaryDirectory() as tmp:
            video = Path(tmp) / "documental_10min.mp4"
            video.write_bytes(b"offline test")
            dur = 660.0
            plan = [{"ini": i * (dur / 4), "fin": (i + 1) * (dur / 4), "escenario": f"s{i}",
                     "focos": [{"clave": f"idea{i}"}],
                     "frases": [{"palabras": [{"w": "uno"}]}]} for i in range(4)]
            video.with_name(video.stem + "_plan.json").write_text(json.dumps(plan), encoding="utf-8")
            base = [
                "La ciudad entera dependía de un canal que parecía imposible de construir y todos dudaban de su éxito.",
                "Cada intento terminaba en inundaciones, deudas y discusiones interminables durante varias décadas.",
                "En 1914 los ingenieros abrieron las compuertas y el nivel del agua bajo sin causar nuevo daño.",
                "El comercio se reordenó y la región dejó de temer a las crecidas que antes paralizaban el puerto.",
                "Prueba a revisar tus supuestos antes de comprometerte con un plan grande y observa cada consecuencia.",
            ]
            textos = [" ".join([frase] * 16) for frase in base]  # más de 180 palabras por capítulo
            capitulos = [
                {"clave": c["clave"], "titulo": c["titulo"], "objetivo": c["objetivo"],
                 "texto": t, "palabras": len(t.split())}
                for c, t in zip(crear_video.CAPITULOS["largo"], textos)
            ]
            narracion = "¿Quién se atrevió a domar el mar? " + " ".join(textos)
            metadata = {"modo": "largo", "titulo": "Documental de validación local de diez minutos",
                        "descripcion": "ALESSANDRO · prueba de calidad local sin publicación.",
                        "narracion": narracion, "capitulos": capitulos, "escenario": "esclusa"}
            mini = video.with_name(video.stem + "_miniatura.jpg")
            mini.write_bytes(b"x" * 6000)
            info = {"streams": [
                {"codec_type": "video", "width": 1920, "height": 1080, "codec_name": "h264", "avg_frame_rate": "60/1"},
                {"codec_type": "audio", "codec_name": "aac", "duration": str(dur)}],
                "format": {"duration": str(dur)}}

            def _ffprobe(ruta):
                if Path(ruta) == mini:
                    return {"streams": [{"codec_type": "video", "width": 1280, "height": 720}]}
                return info

            with patch.object(revisar_calidad, "ffprobe_info", side_effect=_ffprobe), \
                 patch.object(revisar_calidad, "medir_lufs", return_value=(-14.0, -1.5)), \
                 patch.object(revisar_calidad, "_decodificar_completo", return_value=(True, "")):
                result = revisar_calidad.auditar(video, metadata)
            self.assertEqual(result["errores"], [])
            self.assertTrue(result["aprobado"])
            self.assertTrue(any("Capitulos" in check for check in result["checks"]))
            self.assertTrue(any("Cierre" in check for check in result["checks"]))
            self.assertTrue(any("ValorPractico" in check for check in result["checks"]))

    def test_retry_after_supports_seconds_and_http_date(self):
        self.assertEqual(gemini._retry_after(FakeAPIError(429, {"Retry-After": "17"})), 17)
        future = (datetime.now(timezone.utc) + timedelta(seconds=20)).strftime("%a, %d %b %Y %H:%M:%S GMT")
        self.assertGreater(gemini._retry_after(FakeAPIError(503, {"Retry-After": future})), 0)

    def test_429_defers_exhausted_model_and_uses_configured_fallback(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake_models = SimpleNamespace(generate_content=unittest.mock.Mock(side_effect=[
                FakeAPIError(429, {"Retry-After": "120"}),
                SimpleNamespace(text="fallback ok", candidates=[]),
            ]))
            fake_client = SimpleNamespace(models=fake_models)
            with patch.object(gemini.errors, "APIError", FakeAPIError), \
                 patch.object(gemini, "ESTADO_PATH", Path(tmp) / "state.json"), \
                 patch.object(gemini, "_get_cliente", return_value=fake_client), \
                 patch.object(gemini, "ESPERA_INLINE_MAX", 2):
                text, sources, model = gemini.generar("prompt local", modelos=["limited", "fallback"])
            self.assertEqual((text, model), ("fallback ok", "fallback"))
            self.assertEqual(sources, [])
            self.assertEqual(fake_models.generate_content.call_count, 2)
            state = json.loads((Path(tmp) / "state.json").read_text(encoding="utf-8"))
            self.assertIn("limited|search=0", state["modelos"])
            self.assertNotIn("prompt local", json.dumps(state))

    def test_503_retries_with_bounded_backoff_then_succeeds(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake_models = SimpleNamespace(generate_content=unittest.mock.Mock(side_effect=[
                FakeAPIError(503), SimpleNamespace(text="recovered", candidates=[]),
            ]))
            with patch.object(gemini.errors, "APIError", FakeAPIError), \
                 patch.object(gemini, "ESTADO_PATH", Path(tmp) / "state.json"), \
                 patch.object(gemini, "_get_cliente", return_value=SimpleNamespace(models=fake_models)), \
                 patch.object(gemini, "MAX_INTENTOS", 2), \
                 patch.object(gemini, "BACKOFF_BASE", 0.01), \
                 patch.object(gemini, "JITTER_MAX", 0), \
                 patch.object(gemini, "ESPERA_INLINE_MAX", 1), \
                 patch.object(gemini.time, "sleep") as sleep:
                result = gemini.generar("prompt offline", modelos=["busy"])
            self.assertEqual(result[0], "recovered")
            self.assertEqual(fake_models.generate_content.call_count, 2)
            sleep.assert_called_once()

    def test_400_is_not_retried_on_same_model(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake_models = SimpleNamespace(generate_content=unittest.mock.Mock(side_effect=[
                FakeAPIError(400), SimpleNamespace(text="fallback", candidates=[]),
            ]))
            with patch.object(gemini.errors, "APIError", FakeAPIError), \
                 patch.object(gemini, "ESTADO_PATH", Path(tmp) / "state.json"), \
                 patch.object(gemini, "_get_cliente", return_value=SimpleNamespace(models=fake_models)):
                result = gemini.generar("bad request mock", modelos=["bad-request", "fallback"])
            self.assertEqual(result[2], "fallback")
            self.assertEqual(fake_models.generate_content.call_count, 2)

    def _gemini_saturado(self, tmp):
        fake = SimpleNamespace(generate_content=unittest.mock.Mock(side_effect=FakeAPIError(429, {"Retry-After": "120"})))
        return (patch.object(gemini.errors, "APIError", FakeAPIError),
                patch.object(gemini, "ESTADO_PATH", Path(tmp) / "state.json"),
                patch.object(gemini, "_get_cliente", return_value=SimpleNamespace(models=fake)))

    def test_saturated_gemini_falls_back_to_free_openrouter_then_groq(self):
        import io
        import urllib.error
        ok = io.BytesIO(json.dumps({"choices": [{"message": {"content": "<think>x</think>{\"ok\": 1}"}}]}).encode())
        busy = [urllib.error.HTTPError("u", 429, "busy", {}, None) for _ in gemini.OPENROUTER_MODELOS]
        with tempfile.TemporaryDirectory() as tmp:
            a, b, c = self._gemini_saturado(tmp)
            with a, b, c, patch.dict("os.environ", {"OPENROUTER_API_KEY": "or-key", "GROQ_API_KEY": "gq-key"}), \
                 patch.object(gemini.urllib.request, "urlopen", side_effect=[*busy, ok]) as urlopen:
                text, sources, model = gemini.generar("prompt", modelos=["unico"], json_mode=True)
        self.assertEqual((text, sources, model), ('{"ok": 1}', [], "groq:llama-3.3-70b-versatile"))
        pedidos = [json.loads(call.args[0].data)["model"] for call in urlopen.call_args_list]
        self.assertEqual(pedidos, [*gemini.OPENROUTER_MODELOS, "llama-3.3-70b-versatile"])
        self.assertTrue(all(m.endswith(":free") or m == "openrouter/free" for m in gemini.OPENROUTER_MODELOS))
        self.assertEqual(urlopen.call_args_list[0].args[0].full_url, gemini.OPENROUTER_URL)
        self.assertEqual(urlopen.call_args_list[-1].args[0].get_header("Authorization"), "Bearer gq-key")

    def test_saturated_gemini_without_free_keys_keeps_current_behaviour(self):
        with tempfile.TemporaryDirectory() as tmp:
            a, b, c = self._gemini_saturado(tmp)
            with a, b, c, patch.dict("os.environ", {"OPENROUTER_API_KEY": "", "GROQ_API_KEY": ""}), \
                 patch.object(gemini.urllib.request, "urlopen") as urlopen:
                with self.assertRaises(gemini.SinCuota):
                    gemini.generar("prompt", modelos=["unico"])
        urlopen.assert_not_called()

    def test_long_videos_go_to_next_long_day_bogota(self):
        bogota = ZoneInfo("America/Bogota")
        # hermética: el .env local puede fijar otra ZONA_HORARIA u HORA_LARGO
        with patch.dict(subir_youtube.HORAS, {"short": "19:00", "largo": "18:00"}):
            miercoles = subir_youtube.proxima_publicacion(
                ahora=datetime(2026, 11, 25, 14, 0, tzinfo=bogota), tipo="largo", zona=bogota)
            jueves_tarde = subir_youtube.proxima_publicacion(
                ahora=datetime(2026, 11, 26, 18, 0, tzinfo=bogota), tipo="largo", zona=bogota)
        self.assertEqual(miercoles.astimezone(bogota).isoformat(), "2026-11-29T18:00:00-05:00")  # domingo
        self.assertEqual(jueves_tarde.astimezone(bogota).isoformat(), "2026-11-29T18:00:00-05:00")  # domingo

    def test_queue_excludes_published_and_delays_retryable_items(self):
        now = datetime.now(timezone.utc)
        data = {"items": [
            {"id": "pending", "tipo": "short", "estado_produccion": "pendiente", "estado_subida": "pendiente"},
            {"id": "published", "tipo": "short", "estado_produccion": "producido", "estado_subida": "programado", "youtube_id": "preserve"},
            {"id": "waiting", "tipo": "short", "estado_produccion": "error_reintentable", "estado_subida": "pendiente",
             "reintentar_en": (now + timedelta(hours=1)).isoformat()},
            {"id": "permanent", "tipo": "short", "estado_produccion": "error_permanente", "estado_subida": "pendiente"},
        ]}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "calendar.json"
            path.write_text(json.dumps(data), encoding="utf-8")
            with patch.object(calendario, "CALENDARIO_FILE", path):
                queue = calendario.obtener_pendientes()
            self.assertEqual([item["id"] for item in queue], ["pending"])
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), data)

    def test_cache_roundtrip_and_expiry(self):
        with tempfile.TemporaryDirectory() as tmp:
            with patch.object(cache_local, "CACHE", Path(tmp)):
                cache_local.guardar("unit", {"a": 1}, {"ok": True})
                self.assertEqual(cache_local.leer("unit", {"a": 1}), {"ok": True})
                self.assertIsNone(cache_local.leer("unit", {"a": 2}))

    def test_calendar_atomic_save_roundtrip(self):
        data = {"version": 1, "items": [{"id": "keep", "youtube_id": "scheduled"}]}
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "calendar.json"
            with patch.object(calendario, "CALENDARIO_FILE", target):
                calendario.guardar_calendario(data)
            self.assertEqual(json.loads(target.read_text(encoding="utf-8")), data)
            self.assertEqual(list(Path(tmp).glob(".calendario-*.tmp")), [])

    def test_history_registration_is_idempotent(self):
        record = {"tema": "Tema estable", "hechos": []}
        with tempfile.TemporaryDirectory() as tmp, patch.object(investigar, "HISTORIAL", Path(tmp) / "history.txt"):
            investigar.registrar("short", record, "Título validado")
            investigar.registrar("short", record, "Título validado")
            lines = investigar.HISTORIAL.read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(lines), 1)

    def test_planner_assigns_story_environments_per_act(self):
        words = motor_cinematic.DEMO_NARRACION.split()
        times = [(i * 0.38, i * 0.38 + 0.3, word) for i, word in enumerate(words)]
        duration = times[-1][1] + 0.6
        scenes = motor_cinematic.planificar(motor_cinematic.DEMO_NARRACION, motor_cinematic.DEMO,
                                            times, duration, "esclusa")
        self.assertEqual(len(scenes), 4)
        self.assertGreaterEqual(len({scene["escenario"] for scene in scenes}), 2)
        motifs = [focus["tipo_visual"] for scene in scenes for focus in scene["focos"]]
        self.assertTrue(all(motifs[i] not in motifs[max(0, i - 3):i] for i in range(len(motifs)))
                        if len(motifs) > 3 else True)

    def test_editorial_template_has_dedicated_thumbnail_renderer(self):
        template = motor_cinematic.PLANTILLA.read_text(encoding="utf-8")
        self.assertIn("window.miniatura=miniatura", template)

    def test_every_motif_the_mapper_or_gemini_can_pick_is_drawn_by_the_template(self):
        import re
        template = motor_cinematic.PLANTILLA.read_text(encoding="utf-8")
        iconos = template.split("const ICONOS={", 1)[1].split("};", 1)[0]
        dibujados = set(re.findall(r"^\s*(\w+):\[\[", iconos, re.M))
        dibujados |= set(re.findall(r"(\w+):draw\w+", template.split("const EXTRA={", 1)[1].split("};", 1)[0]))
        escenas = set(re.findall(r"^\s*(\w+)\(t,A\)\{", template.split("const ESCENAS={", 1)[1].split("\n};", 1)[0], re.M))
        dibujados |= escenas | {"cifra", "titular"}  # escenas oscuras, drawCifra y drawTitular (fallback de dibujarMotivo)
        self.assertGreaterEqual(len(escenas), 18)  # silla, puerta, caminos, carga, reloj, barco, balanza, multitud...
        humanas = {d for d, _ in motor_cinematic.ESCENAS_HUMANAS.values()}
        self.assertEqual(len(humanas), 19)
        self.assertEqual(humanas - escenas, set())  # las 19 que elige Gemini son escenas humanas, no iconos
        self.assertIn("MADERA='#B08256'", template)  # marrón legible sobre negro
        self.assertEqual(motor_cinematic.FIGURAS - dibujados, set())
        self.assertNotIn("text('CAMBIO'", template)  # sin gráficos con textos de relleno

    def test_dark_minimal_style_has_no_header_grid_card_or_stick_figure(self):
        template = motor_cinematic.PLANTILLA.read_text(encoding="utf-8")
        script = template.split("<script>", 1)[1]
        cuerpo = script.split("function setT(t)", 1)[1].split("\nfunction ", 1)[0]
        self.assertIn("X.fillStyle='#000'", cuerpo)  # fondo negro puro en cada fotograma
        for fuera in ('id="brand"', 'id="act"', "drawObserver", "drawEscena", "svg_escena"):
            self.assertNotIn(fuera, template)
        self.assertIn("#sub{position:absolute;left:6%;width:88%;bottom:21%", template)  # subtítulos abajo
        self.assertNotIn("svg_escena", Path(crear_video.__file__).read_text(encoding="utf-8"))

    def test_autopilot_targets_short_daily_and_long_sunday(self):
        bogota = ZoneInfo("America/Bogota")
        with patch.object(autopiloto, "publicado", return_value=False), patch.object(autopiloto, "ZONA", bogota):
            semana = {d: autopiloto.pendientes(datetime(2026, 11, d, 14, 0, tzinfo=bogota)) for d in range(23, 30)}
        con_largo = {datetime(2026, 11, d).strftime("%a") for d, m in semana.items() if "largo" in m}
        self.assertEqual(con_largo, {"Sun"})
        self.assertTrue(all(m[0] == "short" for m in semana.values()))

    def test_factory_process_lock_excludes_second_owner(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(fabrica, "RAIZ", Path(tmp)):
            with fabrica.bloqueo_proceso():
                with self.assertRaises(RuntimeError):
                    with fabrica.bloqueo_proceso():
                        pass


if __name__ == "__main__":
    unittest.main()
