import sqlite3
import uuid
import csv
from datetime import datetime
from pathlib import Path


# ============================================================
# CONFIGURACIÓN GENERAL
# ============================================================

BASE_DIR = Path(__file__).resolve().parent
DB_NAME = BASE_DIR / "dcu.db"
CSV_NAME = BASE_DIR / "datos_dcu.csv"

# Cambia estos nombres cuando tengas definidas las 4 dimensiones reales.
DIMENSIONES = [
    "Dimensión 1",
    "Dimensión 2",
    "Dimensión 3",
    "Dimensión 4",
]


# ============================================================
# BASE DE DATOS
# ============================================================

def conectar():
    conn = sqlite3.connect(DB_NAME)
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def crear_base_datos():
    conn = conectar()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS estudiantes (
            uuid TEXT PRIMARY KEY,
            nombre TEXT NOT NULL,
            fecha_registro TEXT NOT NULL
        )
    """)

    # Revisar si existe una versión antigua de la tabla evaluaciones
    # que obligaba erróneamente a que todo POST fuera B.
    cursor.execute("""
        SELECT sql
        FROM sqlite_master
        WHERE type = 'table'
          AND name = 'evaluaciones'
    """)
    fila_schema = cursor.fetchone()
    schema_actual = fila_schema[0] if fila_schema and fila_schema[0] else ""

    restriccion_antigua = (
        "momento = 'POST' AND test_version = 'B'" in schema_actual
        or 'momento = "POST" AND test_version = "B"' in schema_actual
    )

    if fila_schema and restriccion_antigua:
        print(
            "\nMigrando base de datos a la regla correcta:"
            "\nPRE A -> POST B"
            "\nPRE B -> POST A"
        )

        cursor.execute("PRAGMA foreign_keys = OFF;")

        cursor.execute("""
            ALTER TABLE evaluaciones
            RENAME TO evaluaciones_antigua
        """)

        cursor.execute("""
            CREATE TABLE evaluaciones (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                estudiante_uuid TEXT NOT NULL,

                momento TEXT NOT NULL
                    CHECK (momento IN ('PRE', 'POST')),

                test_version TEXT NOT NULL
                    CHECK (test_version IN ('A', 'B')),

                dimension_1 INTEGER NOT NULL
                    CHECK (dimension_1 BETWEEN 1 AND 5),

                dimension_2 INTEGER NOT NULL
                    CHECK (dimension_2 BETWEEN 1 AND 5),

                dimension_3 INTEGER NOT NULL
                    CHECK (dimension_3 BETWEEN 1 AND 5),

                dimension_4 INTEGER NOT NULL
                    CHECK (dimension_4 BETWEEN 1 AND 5),

                comentario TEXT,
                fecha_evaluacion TEXT NOT NULL,

                FOREIGN KEY (estudiante_uuid)
                    REFERENCES estudiantes(uuid)
                    ON DELETE CASCADE
            )
        """)

        # Copiar los datos antiguos.
        # Para POST se deriva automáticamente el escenario contrario al PRE.
        cursor.execute("""
            INSERT INTO evaluaciones (
                id,
                estudiante_uuid,
                momento,
                test_version,
                dimension_1,
                dimension_2,
                dimension_3,
                dimension_4,
                comentario,
                fecha_evaluacion
            )
            SELECT
                ev.id,
                ev.estudiante_uuid,
                ev.momento,
                CASE
                    WHEN ev.momento = 'POST' THEN
                        CASE (
                            SELECT pre.test_version
                            FROM evaluaciones_antigua pre
                            WHERE pre.estudiante_uuid = ev.estudiante_uuid
                              AND pre.momento = 'PRE'
                            ORDER BY pre.id DESC
                            LIMIT 1
                        )
                            WHEN 'A' THEN 'B'
                            WHEN 'B' THEN 'A'
                            ELSE ev.test_version
                        END
                    ELSE ev.test_version
                END,
                ev.dimension_1,
                ev.dimension_2,
                ev.dimension_3,
                ev.dimension_4,
                ev.comentario,
                ev.fecha_evaluacion
            FROM evaluaciones_antigua ev
        """)

        cursor.execute("DROP TABLE evaluaciones_antigua")
        cursor.execute("PRAGMA foreign_keys = ON;")

    else:
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS evaluaciones (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                estudiante_uuid TEXT NOT NULL,

                momento TEXT NOT NULL
                    CHECK (momento IN ('PRE', 'POST')),

                test_version TEXT NOT NULL
                    CHECK (test_version IN ('A', 'B')),

                dimension_1 INTEGER NOT NULL
                    CHECK (dimension_1 BETWEEN 1 AND 5),

                dimension_2 INTEGER NOT NULL
                    CHECK (dimension_2 BETWEEN 1 AND 5),

                dimension_3 INTEGER NOT NULL
                    CHECK (dimension_3 BETWEEN 1 AND 5),

                dimension_4 INTEGER NOT NULL
                    CHECK (dimension_4 BETWEEN 1 AND 5),

                comentario TEXT,
                fecha_evaluacion TEXT NOT NULL,

                corrector TEXT NOT NULL DEFAULT 'RB'
                    CHECK (length(trim(corrector)) > 0),

                FOREIGN KEY (estudiante_uuid)
                    REFERENCES estudiantes(uuid)
                    ON DELETE CASCADE
            )
        """)

    # Si una versión anterior no tenía columna "corrector" (revisor),
    # agregarla y dejar todas las evaluaciones existentes como RB.
    cursor.execute("PRAGMA table_info(evaluaciones)")
    columnas_evaluaciones = [fila[1] for fila in cursor.fetchall()]

    if "corrector" not in columnas_evaluaciones:
        print(
            "\nMigrando base de datos para agregar el corrector de "
            "cada evaluación (RB / LM)."
        )

        cursor.execute("PRAGMA foreign_keys = OFF;")

        cursor.execute("""
            ALTER TABLE evaluaciones
            RENAME TO evaluaciones_antigua
        """)

        cursor.execute("""
            CREATE TABLE evaluaciones (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                estudiante_uuid TEXT NOT NULL,

                momento TEXT NOT NULL
                    CHECK (momento IN ('PRE', 'POST')),

                test_version TEXT NOT NULL
                    CHECK (test_version IN ('A', 'B')),

                dimension_1 INTEGER NOT NULL
                    CHECK (dimension_1 BETWEEN 1 AND 5),

                dimension_2 INTEGER NOT NULL
                    CHECK (dimension_2 BETWEEN 1 AND 5),

                dimension_3 INTEGER NOT NULL
                    CHECK (dimension_3 BETWEEN 1 AND 5),

                dimension_4 INTEGER NOT NULL
                    CHECK (dimension_4 BETWEEN 1 AND 5),

                comentario TEXT,
                fecha_evaluacion TEXT NOT NULL,

                corrector TEXT NOT NULL DEFAULT 'RB'
                    CHECK (length(trim(corrector)) > 0),

                FOREIGN KEY (estudiante_uuid)
                    REFERENCES estudiantes(uuid)
                    ON DELETE CASCADE
            )
        """)

        # Todas las evaluaciones existentes quedan asignadas al corrector RB.
        cursor.execute("""
            INSERT INTO evaluaciones (
                id,
                estudiante_uuid,
                momento,
                test_version,
                dimension_1,
                dimension_2,
                dimension_3,
                dimension_4,
                comentario,
                fecha_evaluacion,
                corrector
            )
            SELECT
                ev.id,
                ev.estudiante_uuid,
                ev.momento,
                ev.test_version,
                ev.dimension_1,
                ev.dimension_2,
                ev.dimension_3,
                ev.dimension_4,
                ev.comentario,
                ev.fecha_evaluacion,
                'RB'
            FROM evaluaciones_antigua ev
        """)

        cursor.execute("DROP TABLE evaluaciones_antigua")
        cursor.execute("PRAGMA foreign_keys = ON;")

    # Si una versión anterior permitió duplicados,
    # conservar solo el registro más reciente por estudiante/momento/corrector.
    cursor.execute("""
        DELETE FROM evaluaciones
        WHERE id NOT IN (
            SELECT MAX(id)
            FROM evaluaciones
            GROUP BY estudiante_uuid, momento, corrector
        )
    """)

    # El índice único antiguo (sin corrector) ya no aplica: cada corrector
    # puede tener su propio PRE y su propio POST para el mismo estudiante.
    cursor.execute("""
        DROP INDEX IF EXISTS idx_evaluacion_unica_estudiante_momento
    """)

    # Un estudiante solo puede tener 1 PRE y 1 POST por corrector.
    cursor.execute("""
        CREATE UNIQUE INDEX IF NOT EXISTS
        idx_evaluacion_unica_estudiante_momento_corrector
        ON evaluaciones(estudiante_uuid, momento, corrector)
    """)

    # Corregir cualquier POST histórico según el PRE del mismo
    # estudiante y del mismo corrector.
    cursor.execute("""
        UPDATE evaluaciones
        SET test_version =
            CASE (
                SELECT pre.test_version
                FROM evaluaciones pre
                WHERE pre.estudiante_uuid = evaluaciones.estudiante_uuid
                  AND pre.momento = 'PRE'
                  AND pre.corrector = evaluaciones.corrector
                LIMIT 1
            )
                WHEN 'A' THEN 'B'
                WHEN 'B' THEN 'A'
                ELSE test_version
            END
        WHERE momento = 'POST'
    """)

    conn.commit()
    conn.close()


# ============================================================
# UTILIDADES
# ============================================================

def pedir_opcion(texto, opciones):
    opciones_normalizadas = [op.upper() for op in opciones]

    while True:
        valor = input(texto).strip().upper()

        if valor in opciones_normalizadas:
            return valor

        print(
            f"Valor inválido. Opciones válidas: "
            f"{', '.join(opciones_normalizadas)}"
        )


def pedir_nota(dimension):
    while True:
        try:
            nota = int(input(f"{dimension} [1-5]: ").strip())

            if 1 <= nota <= 5:
                return nota

            print("La nota debe estar entre 1 y 5.")

        except ValueError:
            print("Debes ingresar un número entero entre 1 y 5.")


def calcular_promedio(notas):
    return sum(notas) / len(notas)


def pedir_corrector(texto="Corrector [RB/LM u otro]: "):
    while True:
        valor = input(texto).strip().upper()

        if valor:
            return valor

        print("Debes ingresar el corrector.")


def obtener_version_pre(estudiante_uuid, corrector):
    conn = conectar()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT test_version
        FROM evaluaciones
        WHERE estudiante_uuid = ?
          AND momento = 'PRE'
          AND corrector = ?
        LIMIT 1
    """, (estudiante_uuid, corrector))

    fila = cursor.fetchone()
    conn.close()

    return fila[0] if fila else None


def obtener_version_post_correcta(estudiante_uuid, corrector):
    """
    Regla definitiva (por corrector):
    PRE A -> POST B
    PRE B -> POST A
    """
    version_pre = obtener_version_pre(estudiante_uuid, corrector)

    if version_pre == "A":
        return "B"

    if version_pre == "B":
        return "A"

    return None


def obtener_correctores(estudiante_uuid, momento):
    conn = conectar()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT DISTINCT corrector
        FROM evaluaciones
        WHERE estudiante_uuid = ?
          AND momento = ?
        ORDER BY corrector
    """, (estudiante_uuid, momento))

    correctores = [fila[0] for fila in cursor.fetchall()]
    conn.close()

    return correctores


# ============================================================
# ESTUDIANTES
# ============================================================

def registrar_estudiante():
    print("\n====================================")
    print("REGISTRAR ESTUDIANTE")
    print("====================================")

    nombre = input("Nombre del estudiante: ").strip()

    if not nombre:
        print("El nombre no puede estar vacío.")
        return

    conn = conectar()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT uuid, nombre
        FROM estudiantes
        WHERE LOWER(nombre) = LOWER(?)
    """, (nombre,))

    existente = cursor.fetchone()

    if existente:
        conn.close()

        print("\nYa existe un estudiante con ese nombre.")
        print(f"Nombre: {existente[1]}")
        print(f"UUID:   {existente[0]}")
        return

    estudiante_uuid = str(uuid.uuid4())

    cursor.execute("""
        INSERT INTO estudiantes (
            uuid,
            nombre,
            fecha_registro
        )
        VALUES (?, ?, ?)
    """, (
        estudiante_uuid,
        nombre,
        datetime.now().isoformat(timespec="seconds"),
    ))

    conn.commit()
    conn.close()

    print("\nEstudiante registrado correctamente.")
    print("------------------------------------")
    print(f"Nombre: {nombre}")
    print(f"UUID:   {estudiante_uuid}")
    print("------------------------------------")


def obtener_todos_estudiantes():
    conn = conectar()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT
            nombre,
            uuid,
            fecha_registro
        FROM estudiantes
        ORDER BY LOWER(nombre)
    """)

    estudiantes = cursor.fetchall()
    conn.close()

    return estudiantes


def listar_estudiantes(retornar=False):
    estudiantes = obtener_todos_estudiantes()

    print("\n====================================")
    print("ESTUDIANTES")
    print("====================================")

    if not estudiantes:
        print("No hay estudiantes registrados.")
        return [] if retornar else None

    for i, (nombre, estudiante_uuid, fecha) in enumerate(estudiantes, start=1):
        print(f"{i}. {nombre}")
        print(f"   UUID:  {estudiante_uuid}")
        print(f"   Fecha: {fecha}")
        print()

    if retornar:
        return estudiantes


def buscar_estudiantes_por_nombre(texto=None):
    if texto is None:
        texto = input("\nNombre o parte del nombre: ").strip()

    if not texto:
        print("Debes ingresar un nombre o parte del nombre.")
        return []

    conn = conectar()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT
            nombre,
            uuid,
            fecha_registro
        FROM estudiantes
        WHERE LOWER(nombre) LIKE LOWER(?)
        ORDER BY LOWER(nombre)
    """, (f"%{texto}%",))

    estudiantes = cursor.fetchall()
    conn.close()

    if not estudiantes:
        print("No se encontraron estudiantes.")
        return []

    print("\nResultados")
    print("------------------------------------")

    for i, (nombre, estudiante_uuid, fecha) in enumerate(estudiantes, start=1):
        print(f"{i}. {nombre}")
        print(f"   UUID: {estudiante_uuid}")

    return estudiantes


def buscar_estudiante_por_uuid():
    estudiante_uuid = input("\nUUID del estudiante: ").strip()

    conn = conectar()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT nombre, uuid, fecha_registro
        FROM estudiantes
        WHERE uuid = ?
    """, (estudiante_uuid,))

    estudiante = cursor.fetchone()
    conn.close()

    if not estudiante:
        print("No se encontró un estudiante con ese UUID.")
        return None

    print("\nEstudiante encontrado:")
    print(f"Nombre: {estudiante[0]}")
    print(f"UUID:   {estudiante[1]}")

    return estudiante


def elegir_de_lista(estudiantes):
    if not estudiantes:
        return None

    while True:
        valor = input(
            "\nNúmero del estudiante (0 para cancelar): "
        ).strip()

        if valor == "0":
            return None

        try:
            seleccion = int(valor)

            if 1 <= seleccion <= len(estudiantes):
                nombre, estudiante_uuid, _ = estudiantes[seleccion - 1]
                return nombre, estudiante_uuid

            print("Selección inválida.")

        except ValueError:
            print("Debes ingresar un número.")


def seleccionar_estudiante():
    print("\n¿Cómo deseas seleccionar al estudiante?")
    print("1. Escribir nombre")
    print("2. Listar todos los estudiantes")
    print("3. Ingresar UUID")
    print("0. Cancelar")

    opcion = input("Selecciona una opción: ").strip()

    if opcion == "0":
        return None

    if opcion == "1":
        texto = input("\nNombre o parte del nombre: ").strip()
        resultados = buscar_estudiantes_por_nombre(texto)
        return elegir_de_lista(resultados)

    if opcion == "2":
        estudiantes = listar_estudiantes(retornar=True)
        return elegir_de_lista(estudiantes)

    if opcion == "3":
        estudiante = buscar_estudiante_por_uuid()

        if not estudiante:
            return None

        return estudiante[0], estudiante[1]

    print("Opción inválida.")
    return None


def seleccionar_estudiante_para_evaluacion():
    """
    Flujo rápido para registrar PRE/POST.

    Permite:
    1. listar todos los estudiantes y elegir por número
    2. escribir directamente nombre o parte del nombre
    3. cancelar
    """
    print("\nSELECCIONAR ESTUDIANTE")
    print("------------------------------------")
    print("1. Listar estudiantes")
    print("2. Ingresar nombre")
    print("0. Cancelar")

    opcion = input("Selecciona una opción: ").strip()

    if opcion == "0":
        return None

    if opcion == "1":
        estudiantes = listar_estudiantes(retornar=True)
        return elegir_de_lista(estudiantes)

    if opcion == "2":
        texto = input("\nNombre o parte del nombre: ").strip()
        resultados = buscar_estudiantes_por_nombre(texto)

        if not resultados:
            crear = pedir_opcion(
                "\nNo se encontró. ¿Registrar un estudiante nuevo? [S/N]: ",
                ["S", "N"],
            )

            if crear == "S":
                registrar_estudiante()

                # Intentar nuevamente con el mismo texto.
                resultados = buscar_estudiantes_por_nombre(texto)

                if resultados:
                    return elegir_de_lista(resultados)

            return None

        return elegir_de_lista(resultados)

    print("Opción inválida.")
    return None


def editar_estudiante():
    print("\n====================================")
    print("EDITAR ESTUDIANTE")
    print("====================================")

    estudiante = seleccionar_estudiante()

    if not estudiante:
        return

    nombre_actual, estudiante_uuid = estudiante

    print("\nDatos actuales")
    print("------------------------------------")
    print(f"Nombre: {nombre_actual}")
    print(f"UUID:   {estudiante_uuid}")
    print("------------------------------------")
    print("El UUID es permanente y no se modifica.")

    nuevo_nombre = input(
        f"\nNuevo nombre [{nombre_actual}]: "
    ).strip()

    if not nuevo_nombre:
        nuevo_nombre = nombre_actual

    conn = conectar()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT uuid
        FROM estudiantes
        WHERE LOWER(nombre) = LOWER(?)
          AND uuid <> ?
    """, (
        nuevo_nombre,
        estudiante_uuid,
    ))

    duplicado = cursor.fetchone()

    if duplicado:
        conn.close()
        print("\nYa existe otro estudiante con ese nombre.")
        return

    confirmar = pedir_opcion(
        f"\n¿Guardar nombre como '{nuevo_nombre}'? [S/N]: ",
        ["S", "N"],
    )

    if confirmar == "N":
        conn.close()
        print("Edición cancelada.")
        return

    cursor.execute("""
        UPDATE estudiantes
        SET nombre = ?
        WHERE uuid = ?
    """, (
        nuevo_nombre,
        estudiante_uuid,
    ))

    conn.commit()
    conn.close()

    print("\nEstudiante actualizado correctamente.")
    print(f"Nombre: {nuevo_nombre}")
    print(f"UUID:   {estudiante_uuid}")


# ============================================================
# EVALUACIONES
# ============================================================

def tiene_evaluacion(estudiante_uuid, momento, corrector):
    conn = conectar()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT COUNT(*)
        FROM evaluaciones
        WHERE estudiante_uuid = ?
          AND momento = ?
          AND corrector = ?
    """, (
        estudiante_uuid,
        momento,
        corrector,
    ))

    cantidad = cursor.fetchone()[0]
    conn.close()

    return cantidad > 0


def registrar_evaluacion():
    print("\n====================================")
    print("NUEVA EVALUACIÓN")
    print("====================================")

    estudiante = seleccionar_estudiante_para_evaluacion()

    if not estudiante:
        return

    nombre, estudiante_uuid = estudiante

    print("\n------------------------------------")
    print(f"Estudiante: {nombre}")
    print(f"UUID:       {estudiante_uuid}")
    print("------------------------------------")

    corrector = pedir_corrector(
        "\nCorrector que realiza esta evaluación [RB/LM u otro]: "
    )

    momento = pedir_opcion(
        "\nMomento [PRE/POST]: ",
        ["PRE", "POST"],
    )

    if tiene_evaluacion(estudiante_uuid, momento, corrector):
        print(
            f"\nEste estudiante YA tiene una evaluación {momento} "
            f"del corrector {corrector}."
        )
        print("No se permiten evaluaciones duplicadas.")

        editar = pedir_opcion(
            f"¿Deseas editar el registro {momento} existente "
            f"de {corrector}? [S/N]: ",
            ["S", "N"],
        )

        if editar == "S":
            editar_evaluacion(
                estudiante=(nombre, estudiante_uuid),
                momento_forzado=momento,
                corrector_forzado=corrector,
            )

        return

    # Regla metodológica definitiva (por corrector):
    # PRE A -> POST B
    # PRE B -> POST A
    if momento == "PRE":
        test_version = pedir_opcion(
            "Versión del test PRE [A/B]: ",
            ["A", "B"],
        )
    else:
        test_version = obtener_version_post_correcta(estudiante_uuid, corrector)

        if test_version is None:
            print(
                "\nNo se puede registrar el POST porque este estudiante "
                f"todavía no tiene un PRE registrado para el corrector "
                f"{corrector}."
            )
            print("Registra primero el PRE para determinar el escenario POST.")
            return

        version_pre = obtener_version_pre(estudiante_uuid, corrector)

        print(
            f"Versión PRE:  {version_pre}"
            f"\nVersión POST: {test_version} "
            "(escenario contrario, asignado automáticamente)"
        )

    print("\n------------------------------------")
    print("EVALUACIÓN POR DIMENSIÓN")
    print("Escala: 1 = mínimo | 5 = máximo")
    print("------------------------------------")

    notas = [pedir_nota(dimension) for dimension in DIMENSIONES]

    print("\nComentario de revisión")
    comentario = input("> ").strip()

    promedio = calcular_promedio(notas)

    print("\n====================================")
    print("RESUMEN DE EVALUACIÓN")
    print("====================================")
    print(f"Estudiante: {nombre}")
    print(f"Corrector:  {corrector}")
    print(f"Momento:    {momento}")
    print(f"Test:       {test_version}")

    for dimension, nota in zip(DIMENSIONES, notas):
        print(f"{dimension}: {nota}/5")

    print(f"Promedio:   {promedio:.2f}/5")
    print(f"Comentario: {comentario or '-'}")

    confirmar = pedir_opcion(
        "\n¿Guardar evaluación? [S/N]: ",
        ["S", "N"],
    )

    if confirmar == "N":
        print("Evaluación cancelada.")
        return

    conn = conectar()
    cursor = conn.cursor()

    try:
        cursor.execute("""
            INSERT INTO evaluaciones (
                estudiante_uuid,
                momento,
                test_version,
                dimension_1,
                dimension_2,
                dimension_3,
                dimension_4,
                comentario,
                fecha_evaluacion,
                corrector
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            estudiante_uuid,
            momento,
            test_version,
            notas[0],
            notas[1],
            notas[2],
            notas[3],
            comentario,
            datetime.now().isoformat(timespec="seconds"),
            corrector,
        ))

        conn.commit()

    except sqlite3.IntegrityError as error:
        print(f"\nNo se pudo guardar la evaluación: {error}")
        conn.rollback()
        return

    finally:
        conn.close()

    print("\nEvaluación guardada correctamente.")



def obtener_evaluacion(estudiante_uuid, momento, corrector):
    conn = conectar()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT
            id,
            test_version,
            dimension_1,
            dimension_2,
            dimension_3,
            dimension_4,
            comentario,
            fecha_evaluacion
        FROM evaluaciones
        WHERE estudiante_uuid = ?
          AND momento = ?
          AND corrector = ?
        LIMIT 1
    """, (
        estudiante_uuid,
        momento,
        corrector,
    ))

    evaluacion = cursor.fetchone()
    conn.close()

    return evaluacion


def pedir_nota_edicion(dimension, actual):
    while True:
        valor = input(
            f"{dimension} [actual: {actual}] "
            "(Enter = mantener): "
        ).strip()

        if valor == "":
            return actual

        try:
            nota = int(valor)

            if 1 <= nota <= 5:
                return nota

            print("La nota debe estar entre 1 y 5.")

        except ValueError:
            print("Debes ingresar un número entero entre 1 y 5.")


def editar_evaluacion(estudiante=None, momento_forzado=None, corrector_forzado=None):
    print("\n====================================")
    print("EDITAR EVALUACIÓN PRE / POST")
    print("====================================")

    if estudiante is None:
        estudiante = seleccionar_estudiante()

    if not estudiante:
        return

    nombre, estudiante_uuid = estudiante

    if momento_forzado is None:
        momento = pedir_opcion(
            "\n¿Qué registro deseas editar? [PRE/POST]: ",
            ["PRE", "POST"],
        )
    else:
        momento = momento_forzado

    if corrector_forzado is None:
        correctores_existentes = obtener_correctores(estudiante_uuid, momento)

        if not correctores_existentes:
            print(
                f"\n{nombre} no tiene una evaluación {momento} registrada."
            )
            return

        print(f"\nCorrectores con evaluación {momento} para {nombre}:")
        print(", ".join(correctores_existentes))

        corrector = pedir_corrector(
            "¿Evaluación de qué corrector deseas editar? [RB/LM u otro]: "
        )
    else:
        corrector = corrector_forzado

    evaluacion = obtener_evaluacion(
        estudiante_uuid,
        momento,
        corrector,
    )

    if not evaluacion:
        print(
            f"\n{nombre} no tiene una evaluación {momento} "
            f"del corrector {corrector}."
        )
        return

    (
        evaluacion_id,
        test_actual,
        d1_actual,
        d2_actual,
        d3_actual,
        d4_actual,
        comentario_actual,
        fecha_actual,
    ) = evaluacion

    notas_actuales = [
        d1_actual,
        d2_actual,
        d3_actual,
        d4_actual,
    ]

    print("\n------------------------------------")
    print(f"Estudiante: {nombre}")
    print(f"UUID:       {estudiante_uuid}")
    print(f"Corrector:  {corrector}")
    print(f"Registro:   {momento}")
    print(f"Test:       {test_actual}")
    print(f"Fecha:      {fecha_actual}")
    print("------------------------------------")

    for dimension, nota in zip(DIMENSIONES, notas_actuales):
        print(f"{dimension}: {nota}/5")

    print(
        f"Comentario: "
        f"{comentario_actual if comentario_actual else '-'}"
    )

    print("\nIngresa solo lo que quieras cambiar.")
    print("Presiona Enter para conservar el valor actual.")

    if momento == "PRE":
        while True:
            nuevo_test = input(
                f"\nVersión PRE [actual: {test_actual}] "
                "[A/B, Enter = mantener]: "
            ).strip().upper()

            if nuevo_test == "":
                nuevo_test = test_actual
                break

            if nuevo_test in ("A", "B"):
                break

            print("La versión PRE debe ser A o B.")
    else:
        nuevo_test = obtener_version_post_correcta(estudiante_uuid, corrector)

        if nuevo_test is None:
            print(
                "\nNo se puede determinar la versión POST "
                "porque no existe un PRE registrado."
            )
            return

        version_pre = obtener_version_pre(estudiante_uuid, corrector)

        print(
            f"\nVersión PRE: {version_pre}"
            f"\nVersión POST correcta: {nuevo_test} "
            "(no puede modificarse manualmente)."
        )

    print("\nNOTAS")
    nuevas_notas = [
        pedir_nota_edicion(dimension, actual)
        for dimension, actual in zip(
            DIMENSIONES,
            notas_actuales,
        )
    ]

    print("\nCOMENTARIO")
    print("Comentario actual:")
    print(comentario_actual if comentario_actual else "(vacío)")
    print("\nOpciones:")
    print("- Enter: mantener comentario")
    print("- Escribe un nuevo comentario: reemplazar")
    print("- Escribe BORRAR: dejar comentario vacío")

    nuevo_comentario = input("> ").strip()

    if nuevo_comentario == "":
        nuevo_comentario = comentario_actual
    elif nuevo_comentario.upper() == "BORRAR":
        nuevo_comentario = ""

    print("\n====================================")
    print("NUEVOS DATOS")
    print("====================================")
    print(f"Estudiante: {nombre}")
    print(f"Corrector:  {corrector}")
    print(f"Registro:   {momento}")
    print(f"Test:       {nuevo_test}")

    for dimension, nota in zip(
        DIMENSIONES,
        nuevas_notas,
    ):
        print(f"{dimension}: {nota}/5")

    print(
        f"Comentario: "
        f"{nuevo_comentario if nuevo_comentario else '-'}"
    )

    confirmar = pedir_opcion(
        "\n¿Guardar cambios? [S/N]: ",
        ["S", "N"],
    )

    if confirmar == "N":
        print("Edición cancelada.")
        return

    conn = conectar()
    cursor = conn.cursor()

    try:
        cursor.execute("""
            UPDATE evaluaciones
            SET
                test_version = ?,
                dimension_1 = ?,
                dimension_2 = ?,
                dimension_3 = ?,
                dimension_4 = ?,
                comentario = ?
            WHERE id = ?
        """, (
            nuevo_test,
            nuevas_notas[0],
            nuevas_notas[1],
            nuevas_notas[2],
            nuevas_notas[3],
            nuevo_comentario,
            evaluacion_id,
        ))

        conn.commit()

    except sqlite3.IntegrityError as error:
        conn.rollback()
        print(f"\nNo se pudieron guardar los cambios: {error}")
        return

    finally:
        conn.close()

    print("\nEvaluación actualizada correctamente.")
    print("No se creó ningún registro adicional.")


# ============================================================
# HISTORIAL
# ============================================================

def ver_historial():
    estudiante = seleccionar_estudiante()

    if not estudiante:
        return

    nombre, estudiante_uuid = estudiante

    conn = conectar()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT
            momento,
            test_version,
            dimension_1,
            dimension_2,
            dimension_3,
            dimension_4,
            comentario,
            fecha_evaluacion,
            corrector
        FROM evaluaciones
        WHERE estudiante_uuid = ?
        ORDER BY
            CASE momento
                WHEN 'PRE' THEN 1
                WHEN 'POST' THEN 2
                ELSE 3
            END,
            corrector,
            fecha_evaluacion
    """, (estudiante_uuid,))

    evaluaciones = cursor.fetchall()
    conn.close()

    print("\n====================================")
    print(nombre)
    print(estudiante_uuid)
    print("====================================")

    if not evaluaciones:
        print("Este estudiante no tiene evaluaciones.")
        return

    for evaluacion in evaluaciones:
        momento = evaluacion[0]
        test = evaluacion[1]
        notas = list(evaluacion[2:6])
        comentario = evaluacion[6]
        fecha = evaluacion[7]
        corrector = evaluacion[8]

        print("\n------------------------------------")
        print(f"{momento} - Test {test} - Corrector: {corrector}")
        print("------------------------------------")

        for dimension, nota in zip(DIMENSIONES, notas):
            print(f"{dimension}: {nota}/5")

        print(f"Promedio:   {calcular_promedio(notas):.2f}/5")
        print(f"Comentario: {comentario or '-'}")
        print(f"Fecha:      {fecha}")


# ============================================================
# COMPARACIÓN PRE VS POST
# ============================================================

def obtener_ultima_evaluacion(estudiante_uuid, momento, corrector):
    conn = conectar()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT
            test_version,
            dimension_1,
            dimension_2,
            dimension_3,
            dimension_4
        FROM evaluaciones
        WHERE estudiante_uuid = ?
          AND momento = ?
          AND corrector = ?
        ORDER BY fecha_evaluacion DESC, id DESC
        LIMIT 1
    """, (
        estudiante_uuid,
        momento,
        corrector,
    ))

    fila = cursor.fetchone()
    conn.close()

    return fila


def comparar_pre_post():
    estudiante = seleccionar_estudiante()

    if not estudiante:
        return

    nombre, estudiante_uuid = estudiante

    corrector = pedir_corrector(
        "\n¿Comparar evaluación de qué corrector? [RB/LM u otro]: "
    )

    pre = obtener_ultima_evaluacion(estudiante_uuid, "PRE", corrector)
    post = obtener_ultima_evaluacion(estudiante_uuid, "POST", corrector)

    if not pre:
        print(f"\nEl estudiante no tiene evaluación PRE de {corrector}.")
        return

    if not post:
        print(f"\nEl estudiante no tiene evaluación POST de {corrector}.")
        return

    test_pre = pre[0]
    test_post = "B" if test_pre == "A" else "A"

    notas_pre = list(pre[1:5])
    notas_post = list(post[1:5])

    print("\n====================================")
    print(f"COMPARACIÓN PRE / POST - {nombre} - Corrector {corrector}")
    print("====================================")
    print(f"Secuencia de test: {test_pre} -> {test_post}\n")

    for i, dimension in enumerate(DIMENSIONES):
        diferencia = notas_post[i] - notas_pre[i]

        print(
            f"{dimension}: "
            f"PRE {notas_pre[i]} | "
            f"POST {notas_post[i]} | "
            f"Δ {diferencia:+d}"
        )

    promedio_pre = calcular_promedio(notas_pre)
    promedio_post = calcular_promedio(notas_post)
    diferencia_total = promedio_post - promedio_pre

    print("------------------------------------")
    print(f"Promedio PRE : {promedio_pre:.2f}")
    print(f"Promedio POST: {promedio_post:.2f}")
    print(f"Cambio       : {diferencia_total:+.2f}")


# ============================================================
# EXPORTACIÓN CSV
# ============================================================

def exportar_csv():
    conn = conectar()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT
            e.uuid,
            e.nombre,
            ev.momento,
            CASE
                WHEN ev.momento = 'POST' THEN
                    CASE (
                        SELECT pre.test_version
                        FROM evaluaciones pre
                        WHERE pre.estudiante_uuid = ev.estudiante_uuid
                          AND pre.momento = 'PRE'
                          AND pre.corrector = ev.corrector
                        LIMIT 1
                    )
                        WHEN 'A' THEN 'B'
                        WHEN 'B' THEN 'A'
                        ELSE ev.test_version
                    END
                ELSE ev.test_version
            END AS test_version,
            ev.dimension_1,
            ev.dimension_2,
            ev.dimension_3,
            ev.dimension_4,
            ROUND(
                (
                    ev.dimension_1 +
                    ev.dimension_2 +
                    ev.dimension_3 +
                    ev.dimension_4
                ) / 4.0,
                2
            ) AS promedio,
            ev.comentario,
            ev.fecha_evaluacion,
            ev.corrector
        FROM estudiantes e
        LEFT JOIN evaluaciones ev
            ON e.uuid = ev.estudiante_uuid
        ORDER BY
            LOWER(e.nombre),
            CASE ev.momento
                WHEN 'PRE' THEN 1
                WHEN 'POST' THEN 2
                ELSE 3
            END,
            ev.corrector,
            ev.fecha_evaluacion
    """)

    datos = cursor.fetchall()
    conn.close()

    with open(
        CSV_NAME,
        "w",
        newline="",
        encoding="utf-8-sig",
    ) as archivo:
        writer = csv.writer(archivo)

        writer.writerow([
            "student_uuid",
            "student_name",
            "moment",
            "test_version",
            "dimension_1",
            "dimension_2",
            "dimension_3",
            "dimension_4",
            "average",
            "comments",
            "evaluation_date",
            "reviewer",
        ])

        writer.writerows(datos)

    print("\nDatos exportados correctamente.")
    print("Regla aplicada automáticamente:")
    print("  PRE A -> POST B")
    print("  PRE B -> POST A")
    print(f"Archivo: {CSV_NAME}")


# ============================================================
# MENÚ PRINCIPAL
# ============================================================

def menu():
    crear_base_datos()

    while True:
        print("\n====================================")
        print("       EVALUACIÓN CURSO DCU")
        print("====================================")
        print("1. Registrar estudiante")
        print("2. Registrar evaluación PRE/POST")
        print("3. Buscar estudiante / recuperar UUID")
        print("4. Listar estudiantes")
        print("5. Editar estudiante")
        print("6. Editar evaluación PRE/POST")
        print("7. Ver historial de estudiante")
        print("8. Comparar PRE vs POST")
        print("9. Exportar datos a CSV")
        print("0. Salir")

        opcion = input("\nSelecciona una opción: ").strip()

        if opcion == "1":
            registrar_estudiante()

        elif opcion == "2":
            registrar_evaluacion()

        elif opcion == "3":
            seleccionar_estudiante()

        elif opcion == "4":
            listar_estudiantes()

        elif opcion == "5":
            editar_estudiante()

        elif opcion == "6":
            editar_evaluacion()

        elif opcion == "7":
            ver_historial()

        elif opcion == "8":
            comparar_pre_post()

        elif opcion == "9":
            exportar_csv()

        elif opcion == "0":
            print("\nPrograma finalizado.")
            break

        else:
            print("\nOpción inválida.")


if __name__ == "__main__":
    menu()
