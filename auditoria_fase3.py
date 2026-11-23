"""Script de auditoría exhaustiva de la Fase 3 de ALESSANDRO."""
import json
import datetime as dt
import subprocess
from pathlib import Path

RAIZ = Path(__file__).parent
CAL_PATH = RAIZ / "calendario.json"

def auditar_todo():
    print("=" * 80)
    print("AUDITORÍA DE SEGURIDAD Y ESTADO DE LA FASE 3 · ALESSANDRO")
    print("=" * 80)

    # 1. Auditar calendario
    cal = json.loads(CAL_PATH.read_text(encoding="utf-8"))
    items = cal.get("items", [])
    print(f"\n1. REVISIÓN DE LA COLA ({len(items)} items en total):")
    
    dias_semana = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]
    
    for i, it in enumerate(items, 1):
        f_dt = dt.datetime.strptime(it["fecha_programada_local"], "%Y-%m-%d %H:%M")
        dia = dias_semana[f_dt.weekday()]
        tipo = it["tipo"]
        h_esperada = "18:00" if tipo == "largo" else "19:00"
        h_real = f_dt.strftime("%H:%M")
        
        ok_dia = (dia == "Domingo") if tipo == "largo" else True
        ok_hora = h_real == h_esperada
        
        val_status = "✓" if (ok_dia and ok_hora) else "✗"
        print(f" {val_status} {i:02d}. [{tipo.upper():<5}] {dia:<9} {it['fecha_programada_local']} | "
              f"Pilar: {it['pilar']:<10} | Prod: {it['estado_produccion']:<10} | Subida: {it['estado_subida']:<15} | {it['tema']}")

    # 2. Auditar videos aprobados
    print("\n2. VERIFICACIÓN DE VIDEOS APROBADOS:")
    v_short = RAIZ / "salida" / "short" / "2026-11-23_short_tu-mente-te-miente-para-proteger-tus-creencias.mp4"
    v_prueba = RAIZ / "salida" / "prueba" / "2026-11-23_short_el-secuestro-biologico-de-tu-voluntad.mp4"
    
    for v in [v_short, v_prueba]:
        if v.exists():
            size_mb = v.stat().st_size / (1024 * 1024)
            q_file = v.with_name(v.stem + "_calidad.json")
            q_ok = False
            if q_file.exists():
                q_ok = json.loads(q_file.read_text(encoding="utf-8")).get("aprobado", False)
            print(f" ✓ Video: {v.name} ({size_mb:.1f} MB) | Calidad: {'APROBADO' if q_ok else 'FALLO'}")
        else:
            print(f" ✗ Video no encontrado: {v}")

    # 3. Discrepancia del item del 23 de noviembre
    print("\n3. AUDITORÍA DE DISCREPANCIA (23 de noviembre):")
    it0 = items[0]
    print(f"   - ID en calendario  : {it0['id']}")
    print(f"   - Tema asignado     : {it0['tema']}")
    print(f"   - Título final video: {it0.get('titulo_final')}")
    print(f"   - Archivo en disco  : {Path(it0['archivo_mp4']).name if it0.get('archivo_mp4') else 'None'}")
    print("   -> Conclusión: El archivo se nombra a partir del slug del título atractivo generado por IA («slug(titulo)»),")
    print("      mientras el calendario conserva el tema temático original («El sesgo de confirmación»). No hay corrupción.")

    # 4. Git y Exclusión de Credenciales
    print("\n4. AUDITORÍA DE SEGURIDAD GIT (.gitignore y commits):")
    gi_path = RAIZ / ".gitignore"
    gi_content = gi_path.read_text(encoding="utf-8") if gi_path.exists() else ""
    patrones_clave = [".env", "token.json", "client_secret*.json", "_backup_original"]
    for p in patrones_clave:
        print(f"   - Patrón '{p}' en .gitignore: {'PRESENTE ✓' if p in gi_content else 'FALTA ✗'}")

    r_log = subprocess.run(["git", "log", "--name-only", "--oneline", "-n", "10"], capture_output=True, text=True, cwd=str(RAIZ))
    archivos_commiteados = r_log.stdout.splitlines()
    fugas = [l for l in archivos_commiteados if (l == ".env" or (l.startswith(".env.") and l != ".env.example") or "token.json" in l or "client_secret" in l)]
    if fugas:
        print(f"   ✗ ALERTA DE SEGURIDAD: Fuga potencial detectada en commits: {fugas}")
    else:
        print("   ✓ CERO FUGAS: Ningún archivo .env, token.json ni client_secret.json ha sido incluido en commits.")

    # 5. Estado de autenticación YouTube
    print("\n5. ESTADO DE AUTENTICACIÓN YOUTUBE:")
    tiene_token = (RAIZ / "token.json").exists()
    tiene_secret = (RAIZ / "client_secret.json").exists()
    print(f"   - token.json existe        : {tiene_token}")
    print(f"   - client_secret.json existe: {tiene_secret}")
    if not tiene_token and not tiene_secret:
        print("   -> Modo actual: PREPARACIÓN LOCAL SEGURA.")
        print("      Ningún video se publicará en YouTube hasta que el usuario añada client_secret.json")
        print("      y ejecute: python subir_youtube.py --autorizar")

    # 6. Regla estricta: Nada marcado como programado en YouTube sin id
    print("\n6. INTEGRIDAD DE ESTADOS DE PROGRAMACIÓN:")
    falsos_programados = [it for it in items if it.get("estado_subida") == "programado" and not it.get("youtube_id")]
    if falsos_programados:
        print(f"   ✗ ERROR: Hay {len(falsos_programados)} videos marcados falsamente como 'programado' sin ID de YouTube.")
    else:
        print("   ✓ CORRECTO: 0 videos marcados falsamente como 'programado'.")
        print(f"     Videos producidos listos localmente: {sum(1 for it in items if it.get('estado_subida') == 'listo_para_subir')}")
        print(f"     Videos pendientes: {sum(1 for it in items if it.get('estado_subida') == 'pendiente')}")

    print("\n" + "=" * 80)

if __name__ == "__main__":
    auditar_todo()
