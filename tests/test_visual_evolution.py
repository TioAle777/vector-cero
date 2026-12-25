"""Pruebas unitarias offline de la evolución visual 2.5D de ALESSANDRO."""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import audio_ambiente
import calidad_visual
import escenarios_alessandro
import identidad_alessandro
import media_tools
import motor_cinematic
import storyboard_alessandro
import voz


class VisualEvolutionTests(unittest.TestCase):
    def test_signalstats_metadata_is_parsed_on_ffmpeg_9(self):
        with tempfile.TemporaryDirectory() as tmp:
            video = Path(tmp) / "clip.mp4"
            video.write_bytes(b"video")
            completed = subprocess.CompletedProcess(
                args=[], returncode=0,
                stderr="[Parsed_metadata_1] lavfi.signalstats.YAVG=41.5\n"
                       "[Parsed_metadata_1] lavfi.signalstats.YMAX=235\n",
                stdout="",
            )
            with patch("calidad_visual.subprocess.run", return_value=completed) as run:
                stats = calidad_visual._muestrear_frames_stats(video, 10)
            self.assertEqual(len(stats), 5)
            self.assertEqual(stats[0]["yavg"], 41.5)
            self.assertEqual(stats[0]["ymax"], 235.0)
            self.assertIn("signalstats,metadata=print", run.call_args.args[0])

    def test_thumbnail_renderer_uses_scenario_aware_template(self):
        template = (motor_cinematic.RAIZ / "plantillas" / "miniatura_cinematic.html").read_text(encoding="utf-8")
        self.assertIn("plantillas\" / \"miniatura_cinematic.html", __import__("inspect").getsource(motor_cinematic.miniatura))
        self.assertIn("datos.escenario", template)
        self.assertIn("bg-' + pilar", template)
        self.assertIn("Liberation Sans", template)

    def test_abbreviation_regex_keeps_spanish_ordinal_and_units(self):
        import revisar_calidad
        self.assertEqual(revisar_calidad.ABREVIATURAS.findall("n.º 4, 12 km² y 8 m³"), ["n.º", "km²", "m³"])

    def test_alessandro_character_consistency_locked(self):
        p1 = identidad_alessandro.validar_personaje({"pose": "despertando", "expresion": "ansioso"})
        p2 = identidad_alessandro.validar_personaje({"pose": "inventada", "expresion": "rara"})
        self.assertEqual(p1["vestuario"], p2["vestuario"])
        self.assertEqual(p1["proporciones"], p2["proporciones"])
        self.assertEqual(p2["pose"], "de_pie")
        self.assertEqual(p2["expresion"], "sereno")

    def test_storyboard_varies_scenes_and_matches_narration(self):
        texto = (
            "Cada mañana prometes que hoy será diferente, pero terminas repitiendo los mismos hábitos. "
            "Apagas la alarma, miras la pantalla del teléfono y el reloj avanza sin piedad. "
            "Tu cerebro prefiere la recompensa inmediata antes que el esfuerzo que cambia tu futuro. "
            "Cuando miras al espejo con honestidad, comprendes que la disciplina abre una puerta hacia la cima."
        )
        pal = [(i * 0.4, i * 0.4 + 0.32, w) for i, w in enumerate(texto.split())]
        dur = pal[-1][1] + 0.6
        plan = motor_cinematic.planificar(texto, [], pal, dur, "tunel")
        self.assertEqual(len(plan), 4)
        escenas_25d = [s for a in plan for s in a.get("escenas_25d", [])]
        self.assertGreaterEqual(len(escenas_25d), 4)
        qa = calidad_visual.auditar_visual(plan, dur=dur)
        self.assertTrue(qa["aprobado"], qa)
        self.assertGreaterEqual(qa["escenarios_unicos"], 4)

    def test_all_18_environments_valid_in_template(self):
        tpl = motor_cinematic.PLANTILLA_25D.read_text(encoding="utf-8")
        for nombre in escenarios_alessandro.listar_escenarios():
            self.assertIn("drawEnvironmentProps", tpl)
            self.assertIn(nombre, escenarios_alessandro.ESCENARIOS_25D)

    def test_audio_ambiente_generates_valid_wav(self):
        with tempfile.TemporaryDirectory() as tmp:
            wav = Path(tmp) / "sfx.wav"
            escenas = [
                {"ini": 0.0, "sfx": "impacto_profundo"},
                {"ini": 2.0, "sfx": "tic_tac"},
                {"ini": 4.0, "sfx": "campana_dorada"},
            ]
            audio_ambiente.generar_pista_cinematic(escenas, 6.0, wav)
            self.assertTrue(wav.exists() and wav.stat().st_size > 1000)

    def test_chromium_args_linux_vs_windows_compatibility(self):
        linux_args = media_tools.chromium_args(platform="linux")
        win_args = media_tools.chromium_args(platform="win32")
        self.assertIn("--no-sandbox", linux_args)
        self.assertIn("--disable-dev-shm-usage", linux_args)
        self.assertNotIn("--no-sandbox", win_args)
        self.assertNotIn("--disable-dev-shm-usage", win_args)
        for base_flag in ("--disable-gpu-vsync", "--force-color-profile=srgb"):
            self.assertIn(base_flag, linux_args)
            self.assertIn(base_flag, win_args)

    def test_long_660s_plan_scales_with_supporting_shots_and_tramo_slicing(self):
        oraciones = [
            "Cada mañana prometes cambiar tus hábitos pero miras la pantalla del teléfono.",
            "Cuando anotas en tu diario un paso concreto, el sistema trabaja a tu favor.",
            "Un crecimiento del 12 por ciento mensual multiplica el resultado con el tiempo.",
            "La disciplina silenciosa supera la recompensa inmediata en la bifurcación final.",
        ]
        texto = " ".join(oraciones * 30)  # ~1440 palabras
        pal = [(i * 0.45, i * 0.45 + 0.36, w) for i, w in enumerate(texto.split())]
        dur = pal[-1][1] + 0.6
        self.assertGreaterEqual(dur, 600.0)
        plan = motor_cinematic.planificar(texto, [], pal, dur, "tunel")
        self.assertEqual(len(plan), 4)
        qa = calidad_visual.auditar_visual(plan, dur=dur)
        self.assertTrue(qa["aprobado"], qa)
        escenas_25d = [s for a in plan for s in a["escenas_25d"]]
        apoyos = [s.get("plano_apoyo") for s in escenas_25d if s.get("plano_apoyo")]
        self.assertGreaterEqual(len(apoyos), 5)
        self.assertTrue(set(apoyos).issubset(set(storyboard_alessandro.PLANOS_APOYO)))
        self.assertTrue(all(a != b for a, b in zip(apoyos, apoyos[1:])))
        motifs = [f["tipo_visual"] for a in plan for f in a["focos"]]
        self.assertTrue(all(motifs[i] not in motifs[max(0, i - 3):i] for i in range(len(motifs))))

        payload = motor_cinematic._payload_25d(plan)
        tramo = motor_cinematic._payload_tramo(payload, dur * 0.4, dur * 0.6)
        self.assertLess(len(tramo["escenas"]), len(payload["escenas"]))
        self.assertGreater(len(tramo["escenas"]), 2)
        self.assertLess(len(tramo["subtitulos"]), len(payload["subtitulos"]))

        tpl = motor_cinematic.PLANTILLA_25D.read_text(encoding="utf-8")
        self.assertIn("drawSupportingShot", tpl)
        self.assertIn(".word.speaking", tpl)

    def test_voz_adapter_profiles_and_long_pauses(self):
        class FakeAdapter(voz.AdaptadorTTS):
            nombre = "fake"

            def sintetizar(self, texto, salida_audio, perfil):
                Path(salida_audio).write_bytes(b"fake-audio")
                return [(0.0, 0.2, w) for w in texto.split()]

        perfil_doc = voz.resolver_perfil(voz.VOZ_LARGO)
        self.assertEqual(perfil_doc.nombre, "documental")
        self.assertNotEqual((perfil_doc.rate, perfil_doc.pitch), ("+4%", "+3Hz"))
        with patch.dict(os.environ, {"TTS_RATE": "-3%", "TTS_PITCH": "-2Hz"}):
            custom = voz.resolver_perfil(perfil="narrativo")
        self.assertEqual((custom.rate, custom.pitch), ("-3%", "-2Hz"))

        largo = " ".join(["Esta oración completa explica cómo funciona la disciplina diaria."] * 140)
        segs = voz.segmentar_locucion(largo, max_chars=1350, pausa_parrafo=0.45, pausa_capitulo=0.72)
        self.assertGreaterEqual(len(segs), 5)
        self.assertEqual(segs[-1][1], 0.0)
        self.assertTrue(any(p == 0.72 for _, p in segs[:-1]))
        self.assertTrue(any(p == 0.45 for _, p in segs[:-1]))

        voz.registrar_proveedor("fake_unit", FakeAdapter)
        try:
            with tempfile.TemporaryDirectory() as tmp, \
                 patch.object(voz.cache_local, "CACHE", Path(tmp) / "cache"):
                out = Path(tmp) / "voz.mp3"
                pal = voz.narrar("Prueba de adaptador limpio.", out, proveedor="fake_unit")
                self.assertTrue(out.exists())
                self.assertEqual([w for _, _, w in pal], ["Prueba", "de", "adaptador", "limpio."])
        finally:
            voz.PROVEEDORES_TTS.pop("fake_unit", None)


if __name__ == "__main__":
    unittest.main()
