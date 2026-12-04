"""Pruebas unitarias offline de la evolución visual 2.5D de ALESSANDRO."""
import tempfile
import unittest
from pathlib import Path

import audio_ambiente
import calidad_visual
import escenarios_alessandro
import identidad_alessandro
import motor_cinematic
import storyboard_alessandro


class VisualEvolutionTests(unittest.TestCase):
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


if __name__ == "__main__":
    unittest.main()
