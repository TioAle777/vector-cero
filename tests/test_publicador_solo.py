import ast
import json
import os
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch
from zoneinfo import ZoneInfo

import calendario
import publicador_solo
import subir_youtube


class SafePublisherTests(unittest.TestCase):
    def test_safe_mode_rejects_personal_channel_token(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            expected = root / "token_alessandro.json"
            personal = root / "token.json"
            expected.write_text("{}", encoding="utf-8")
            personal.write_text("{}", encoding="utf-8")
            with patch.object(publicador_solo, "EXPECTED_TOKEN", expected), \
                 patch.object(subir_youtube, "TOKEN", personal), \
                 patch.dict(os.environ, {"YOUTUBE_TOKEN": "token.json", "PUBLICAR_YOUTUBE": "true"}):
                self.assertEqual(publicador_solo.seguridad_ok(), (False, "El token efectivo no es token_alessandro.json"))

    def test_safe_publisher_module_does_not_import_production_or_gemini(self):
        tree = ast.parse(Path(publicador_solo.__file__).read_text(encoding="utf-8"))
        modules = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                modules.extend(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                modules.append(node.module or "")
        self.assertNotIn("gemini", modules)
        self.assertNotIn("crear_video", modules)
        self.assertNotIn("fabrica", modules)

    def test_empty_safe_cycle_does_not_upload_or_mutate_calendar(self):
        calendar_data = {"items": [{"id": "scheduled", "estado_subida": "programado", "youtube_id": "keep"}]}
        with patch.object(publicador_solo, "seguridad_ok", return_value=(True, "ok")), \
             patch.object(calendario, "cargar_calendario", return_value=calendar_data), \
             patch.object(calendario, "actualizar_item") as update, \
             patch.object(calendario, "inicializar_reserva", side_effect=AssertionError("production path called")), \
             patch.object(subir_youtube, "subir") as upload:
            result = publicador_solo.ciclo_solo_publicaciones()
        self.assertEqual(result, {"candidatos": 0, "programados": 0, "bloqueado": False})
        update.assert_not_called()
        upload.assert_not_called()
        self.assertEqual(calendar_data["items"][0]["youtube_id"], "keep")

    def test_safe_cycle_uploads_only_candidate_and_merges_its_calendar_fields(self):
        item = {"id": "approved-short", "tipo": "short", "estado_subida": "listo_para_subir"}
        calendar_data = {"items": [item]}
        video = Path("C:/production/approved.mp4")
        meta = {"modo": "short", "titulo": "Video aprobado"}
        # siempre en el futuro: una fecha fija caduca y el publicador (bien hecho) la reprograma
        date = datetime.now(timezone.utc).replace(microsecond=0) + timedelta(days=3)
        with patch.object(publicador_solo, "seguridad_ok", return_value=(True, "ok")), \
             patch.object(calendario, "cargar_calendario", return_value=calendar_data), \
             patch.object(publicador_solo, "_candidato", return_value=(video, meta, date)), \
             patch.object(calendario, "actualizar_item") as update, \
             patch.object(subir_youtube, "subir", return_value="new-video-id") as upload:
            result = publicador_solo.ciclo_solo_publicaciones()
        self.assertEqual(result["programados"], 1)
        upload.assert_called_once_with(video, meta, publicar_en=date, crear_lista_si_falta=False)
        update.assert_called_once()
        self.assertEqual(update.call_args.args[0], "approved-short")
        self.assertEqual(update.call_args.args[1]["youtube_id"], "new-video-id")

    def test_candidate_requires_approved_production_path_and_current_qa(self):
        now = datetime(2026, 11, 25, 14, tzinfo=timezone.utc)
        scheduled = "2026-11-29T23:00:00Z"  # domingo 18:00 en Bogotá
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            output = root / "salida" / "largo"
            output.mkdir(parents=True)
            video = output / "documental.mp4"
            video.write_bytes(b"offline fixture")
            meta = {"modo": "largo", "titulo": "Documental aprobado"}
            video.with_suffix(".json").write_text(json.dumps(meta), encoding="utf-8")
            item = {"id": "long-approved", "tipo": "largo", "estado_produccion": "producido",
                    "estado_calidad": "aprobado", "estado_subida": "listo_para_subir",
                    "fecha_programada_utc": scheduled, "archivo_mp4": str(video)}
            with patch.object(publicador_solo, "ROOT", root), \
                 patch.object(publicador_solo, "ZONE", ZoneInfo("America/Bogota")), \
                 patch.object(publicador_solo.revisar_calidad, "auditar", return_value={"aprobado": True}) as audit:
                candidate = publicador_solo._candidato(item, now)
                audit.assert_called_once()
                self.assertEqual(candidate[0], video)
                audit.return_value = {"aprobado": False}
                self.assertIsNone(publicador_solo._candidato(item, now))
            item["estado_calidad"] = "revision_requerida"
            with patch.object(publicador_solo, "ROOT", root), \
                 patch.object(publicador_solo.revisar_calidad, "auditar", side_effect=AssertionError("unapproved item audited")):
                self.assertIsNone(publicador_solo._candidato(item, now))

    def test_safe_publish_does_not_create_missing_playlist(self):
        api = unittest.mock.Mock()
        api.playlists.return_value.list.return_value.execute.return_value = {"items": []}
        self.assertIsNone(subir_youtube.lista_archivo(api, crear_si_falta=False))
        api.playlists.return_value.insert.assert_not_called()

    def test_test_and_nested_output_paths_are_never_publishable(self):
        self.assertFalse(publicador_solo._ruta_produccion(Path("salida/prueba/test.mp4"), "short"))
        self.assertFalse(publicador_solo._ruta_produccion(Path("salida/short/qa/test.mp4"), "short"))


if __name__ == "__main__":
    unittest.main()
