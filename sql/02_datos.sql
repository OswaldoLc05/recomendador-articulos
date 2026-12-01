-- =====================================================================
-- GameGraph · 02_datos.sql  ·  Datos iniciales (seeding) de PostgreSQL
-- Ejecutar después de 01_esquema.sql:  psql "$PG_URL" -f sql/02_datos.sql
-- Contraseña de todos los usuarios de prueba: GameGraph2026
-- =====================================================================

BEGIN;

INSERT INTO usuarios (id, nombre, email, password_hash, rol, pais) VALUES
 (1,  'Stephanie', 'stephanie@gamegraph.mx', crypt('GameGraph2026', gen_salt('bf')), 'admin',  'México'),
 (2,  'Carlos',    'carlos@gamegraph.mx',    crypt('GameGraph2026', gen_salt('bf')), 'editor', 'México'),
 (3,  'Ana',       'ana@gamegraph.mx',       crypt('GameGraph2026', gen_salt('bf')), 'editor', 'Colombia'),
 (4,  'Luis',      'luis@gamegraph.mx',      crypt('GameGraph2026', gen_salt('bf')), 'editor', 'Argentina'),
 (5,  'María',     'maria@gamegraph.mx',     crypt('GameGraph2026', gen_salt('bf')), 'editor', 'España'),
 (6,  'Diego',     'diego@gamegraph.mx',     crypt('GameGraph2026', gen_salt('bf')), 'editor', 'Chile'),
 (7,  'Sofía',     'sofia@gamegraph.mx',     crypt('GameGraph2026', gen_salt('bf')), 'editor', 'México'),
 (8,  'Javier',    'javier@gamegraph.mx',    crypt('GameGraph2026', gen_salt('bf')), 'editor', 'Perú'),
 (9,  'Valeria',   'valeria@gamegraph.mx',   crypt('GameGraph2026', gen_salt('bf')), 'lector', 'México'),
 (10, 'Andrés',    'andres@gamegraph.mx',    crypt('GameGraph2026', gen_salt('bf')), 'lector', 'Colombia');

INSERT INTO juegos (id, nombre, genero, plataforma) VALUES
 (1,  'Elden Ring',                  'RPG',          'Multiplataforma'),
 (2,  'Baldur''s Gate 3',            'RPG',          'PC'),
 (3,  'Zelda: Tears of the Kingdom', 'Aventura',     'Nintendo Switch'),
 (4,  'Hollow Knight',               'Metroidvania', 'Multiplataforma'),
 (5,  'Hades II',                    'Roguelike',    'Multiplataforma'),
 (6,  'Valorant',                    'Shooter',      'PC'),
 (7,  'Call of Duty: Black Ops 6',   'Shooter',      'Multiplataforma'),
 (8,  'EA Sports FC 25',             'Deportes',     'Multiplataforma'),
 (9,  'Minecraft',                   'Sandbox',      'Multiplataforma'),
 (10, 'Stardew Valley',              'Simulación',   'Multiplataforma');

INSERT INTO articulos (id, titulo, tipo, autor_id, juego_id, fecha_publicacion) VALUES
 (1,  'Elden Ring: guía definitiva para principiantes',        'guía',    2,  1,  '2025-11-02'),
 (2,  'Reseña de Baldur''s Gate 3: el RPG que lo cambió todo', 'reseña',  3,  2,  '2025-12-10'),
 (3,  'Los mejores builds de mago en Elden Ring',              'guía',    5,  1,  '2026-01-05'),
 (4,  'Tears of the Kingdom: 10 secretos que no conocías',     'guía',    7,  3,  '2026-01-20'),
 (5,  'Reseña de Hollow Knight: una obra maestra indie',       'reseña',  4,  4,  '2026-02-03'),
 (6,  'Valorant: todos los cambios del nuevo parche',          'noticia', 6,  6,  '2026-02-14'),
 (7,  'Hades II recibe su actualización más grande',           'noticia', 8,  5,  '2026-03-01'),
 (8,  'Cómo empezar en Stardew Valley sin estresarte',         'guía',    9,  10, '2026-03-12'),
 (9,  'Black Ops 6: análisis del modo zombis',                 'reseña',  10, 7,  '2026-03-25'),
 (10, 'Baldur''s Gate 3: guía de compañeros y romances',       'guía',    3,  2,  '2026-04-02'),
 (11, 'EA Sports FC 25: las mejores tácticas',                 'guía',    6,  8,  '2026-04-15'),
 (12, 'Minecraft: 15 construcciones increíbles',               'guía',    10, 9,  '2026-04-28'),
 (13, 'Elden Ring: los jefes más difíciles',                   'guía',    4,  1,  '2026-05-06'),
 (14, 'Hollow Knight: los secretos del mapa',                  'guía',    5,  4,  '2026-05-20'),
 (15, 'Reseña de Hades II: el roguelike perfecto',             'reseña',  1,  5,  '2026-06-01'),
 (16, 'Valorant: guía de agentes para novatos',                'guía',    8,  6,  '2026-06-18'),
 (17, 'Stardew Valley: novedades de la comunidad',             'noticia', 3,  10, '2026-07-04'),
 (18, 'Tears of the Kingdom: reseña dos años después',         'reseña',  9,  3,  '2026-07-22'),
 (19, 'Minecraft llega a más escuelas',                        'noticia', 2,  9,  '2026-08-09'),
 (20, 'Black Ops 6: las armas más fuertes de la temporada',    'guía',    7,  7,  '2026-09-01');

INSERT INTO seguidores (seguidor_id, seguido_id, desde) VALUES
 (1, 2, '2025-01-10'), (1, 7, '2025-02-14'), (2, 3, '2025-03-01'), (2, 7, '2025-03-20'),
 (3, 4, '2025-04-05'), (3, 6, '2025-04-18'), (4, 5, '2025-05-02'), (5, 1, '2025-05-30'),
 (6, 10, '2025-06-11'), (7, 2, '2025-06-25'), (7, 8, '2025-07-08'), (8, 9, '2025-08-15'),
 (9, 10, '2025-09-01'), (10, 4, '2025-10-12');

INSERT INTO calificaciones (usuario_id, articulo_id, estrellas, fecha) VALUES
 (1, 1, 5, '2026-03-01'), (1, 2, 4, '2026-03-05'), (1, 5, 5, '2026-03-10'),
 (2, 1, 4, '2026-02-01'), (2, 2, 5, '2026-02-03'), (2, 7, 5, '2026-03-04'), (2, 10, 4, '2026-04-06'), (2, 4, 3, '2026-02-20'),
 (3, 1, 5, '2026-01-11'), (3, 3, 4, '2026-01-15'), (3, 13, 4, '2026-05-10'),
 (4, 2, 5, '2026-01-02'), (4, 8, 3, '2026-03-15'), (4, 18, 4, '2026-07-25'),
 (5, 5, 5, '2026-02-10'), (5, 14, 4, '2026-05-22'), (5, 15, 5, '2026-06-03'),
 (6, 9, 4, '2026-03-27'), (6, 11, 5, '2026-04-16'), (6, 20, 4, '2026-09-03'),
 (7, 5, 4, '2026-02-12'), (7, 7, 5, '2026-03-02'), (7, 12, 3, '2026-05-01'), (7, 14, 5, '2026-05-25'),
 (8, 6, 4, '2026-02-15'), (8, 16, 5, '2026-06-20'), (8, 9, 3, '2026-03-30'),
 (9, 8, 5, '2026-03-13'), (9, 17, 4, '2026-07-05'), (9, 12, 4, '2026-04-30'),
 (10, 9, 5, '2026-03-26'), (10, 20, 5, '2026-09-02'), (10, 12, 4, '2026-04-29'), (10, 19, 3, '2026-08-10');

-- Contadores desnormalizados a partir de las calificaciones cargadas
UPDATE articulos a
   SET total_calificaciones = c.total, suma_calificaciones = c.suma
  FROM (SELECT articulo_id, COUNT(*) AS total, SUM(estrellas) AS suma
          FROM calificaciones GROUP BY articulo_id) c
 WHERE a.id = c.articulo_id;

-- Sincroniza las secuencias de identidad con los ids insertados a mano
SELECT setval(pg_get_serial_sequence('usuarios',  'id'), (SELECT MAX(id) FROM usuarios));
SELECT setval(pg_get_serial_sequence('juegos',    'id'), (SELECT MAX(id) FROM juegos));
SELECT setval(pg_get_serial_sequence('articulos', 'id'), (SELECT MAX(id) FROM articulos));

COMMIT;
