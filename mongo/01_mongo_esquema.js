// =====================================================================
// GameGraph · Proyecto final Bases de Datos Avanzadas
// 01_mongo_esquema.js · Creación de la base de datos no relacional (MongoDB Atlas)
// Responsable: Oswaldo Lucio (experto en base de datos no relacional)
//
// Ejecutar con mongosh (o el shell integrado de Compass):
//   mongosh "$MONGO_URL" --file mongo/01_mongo_esquema.js
//
// Colecciones:
//   contenidos  -> cuerpo de cada artículo. Esquema flexible: una reseña, una
//                  guía y una noticia guardan campos distintos (polimorfismo).
//   comentarios -> comentarios de los lectores sobre cada artículo.
//   bitacora    -> registro de actividad; se borra sola a los 90 días (TTL).
// La relación con PostgreSQL es por articulo_id / usuario_id (mismos ids).
// =====================================================================

const gg = db.getSiblingDB("gamegraph");

// Re-ejecutable: borra las colecciones si ya existen
["contenidos", "comentarios", "bitacora"].forEach(c => gg.getCollection(c).drop());

// ------------------------------------------------------ COLECCIONES ---

gg.createCollection("contenidos", {
  validator: {
    $jsonSchema: {
      bsonType: "object",
      required: ["articulo_id", "tipo", "cuerpo", "version", "actualizado_en"],
      properties: {
        articulo_id:    { bsonType: "int", minimum: 1, description: "id del artículo en PostgreSQL" },
        tipo:           { enum: ["reseña", "guía", "noticia"] },
        cuerpo:         { bsonType: "string", minLength: 10 },
        etiquetas:      { bsonType: "array", items: { bsonType: "string" } },
        detalles:       { bsonType: "object", description: "campos propios de cada tipo" },
        version:        { bsonType: "int", minimum: 1, description: "control de concurrencia optimista" },
        actualizado_en: { bsonType: "date" }
      }
    }
  },
  validationLevel: "strict",
  validationAction: "error"
});

gg.createCollection("comentarios", {
  validator: {
    $jsonSchema: {
      bsonType: "object",
      required: ["articulo_id", "usuario_id", "autor", "texto", "fecha"],
      properties: {
        articulo_id: { bsonType: "int", minimum: 1 },
        usuario_id:  { bsonType: "int", minimum: 1 },
        autor:       { bsonType: "string" },
        texto:       { bsonType: "string", minLength: 1, maxLength: 1000 },
        likes:       { bsonType: "int", minimum: 0 },
        fecha:       { bsonType: "date" }
      }
    }
  }
});

gg.createCollection("bitacora", {
  validator: {
    $jsonSchema: {
      bsonType: "object",
      required: ["usuario_id", "accion", "fecha"],
      properties: {
        usuario_id: { bsonType: "int" },
        accion:     { bsonType: "string" },
        detalle:    { bsonType: "object" },
        fecha:      { bsonType: "date" }
      }
    }
  }
});

// ---------------------------------------------------------- ÍNDICES ---
gg.contenidos.createIndex({ articulo_id: 1 }, { unique: true, name: "ux_articulo" });
gg.contenidos.createIndex({ etiquetas: 1 }, { name: "ix_etiquetas" });
gg.contenidos.createIndex({ cuerpo: "text", etiquetas: "text" },
                          { name: "tx_busqueda", default_language: "spanish" });
gg.comentarios.createIndex({ articulo_id: 1, fecha: -1 }, { name: "ix_articulo_fecha" });
gg.bitacora.createIndex({ fecha: 1 }, { expireAfterSeconds: 60 * 60 * 24 * 90, name: "ttl_90_dias" });
gg.bitacora.createIndex({ usuario_id: 1, fecha: -1 }, { name: "ix_usuario_fecha" });

// ------------------------------------------------------------ DATOS ---
const hoy = new Date();
const c = (id, tipo, cuerpo, etiquetas, detalles) => ({
  articulo_id: NumberInt(id), tipo, cuerpo, etiquetas, detalles,
  version: NumberInt(1), actualizado_en: hoy
});

gg.contenidos.insertMany([
  c(1,  "guía",    "Todo lo que necesitas para sobrevivir tus primeras horas en las Tierras Intermedias.", ["elden ring", "principiantes", "rpg"],
    { dificultad: "básica", pasos: ["Elige al Vagabundo", "Consigue a Torrente", "Explora Necrolimbo"] }),
  c(2,  "reseña",  "Baldur's Gate 3 redefine el rol por turnos con libertad total y personajes memorables.", ["baldurs gate 3", "rpg"],
    { nota_autor: 10, pros: ["Libertad de decisiones", "Doblaje"], contras: ["Acto 3 exigente"], horas_jugadas: 120 }),
  c(3,  "guía",    "Los builds de hechicería más poderosos para cada etapa del juego.", ["elden ring", "magia", "builds"],
    { dificultad: "intermedia", pasos: ["Sube Inteligencia", "Consigue el Bastón de Lusat", "Usa Cometa Azur"] }),
  c(4,  "guía",    "Diez secretos de Hyrule que la mayoría de jugadores pasa por alto.", ["zelda", "secretos"],
    { dificultad: "básica", pasos: ["Revisa los pozos", "Combina flechas", "Busca santuarios ocultos"] }),
  c(5,  "reseña",  "Hollow Knight combina exploración, combate preciso y una atmósfera inolvidable.", ["hollow knight", "indie", "metroidvania"],
    { nota_autor: 9, pros: ["Arte", "Música"], contras: ["Curva de dificultad"], horas_jugadas: 45 }),
  c(6,  "noticia", "El nuevo parche de Valorant ajusta agentes y renueva un mapa competitivo.", ["valorant", "parche"],
    { fuente: "Riot Games", enlace: "https://playvalorant.com" }),
  c(7,  "noticia", "Hades II recibe su actualización de contenido más grande hasta la fecha.", ["hades ii", "actualización"],
    { fuente: "Supergiant Games", enlace: "https://www.supergiantgames.com" }),
  c(8,  "guía",    "Una guía tranquila para tu primer año en el Valle Stardew.", ["stardew valley", "principiantes"],
    { dificultad: "básica", pasos: ["Planta chirivías", "Mejora la regadera", "Haz amigos en el pueblo"] }),
  c(9,  "reseña",  "El modo zombis de Black Ops 6 vuelve a sus raíces con mapas por rondas.", ["call of duty", "zombis"],
    { nota_autor: 8, pros: ["Mapas por rondas"], contras: ["Microtransacciones"], horas_jugadas: 30 }),
  c(10, "guía",    "Cómo desbloquear a cada compañero y sus historias de romance.", ["baldurs gate 3", "romances"],
    { dificultad: "intermedia", pasos: ["Gana aprobación", "Completa su misión personal", "Habla en el campamento"] }),
  c(11, "guía",    "Las formaciones y tácticas más efectivas del modo Ultimate Team.", ["ea sports fc", "tácticas"],
    { dificultad: "avanzada", pasos: ["Usa 4-2-3-1", "Ajusta la presión", "Rota la plantilla"] }),
  c(12, "guía",    "Quince construcciones para inspirar tu próximo mundo de Minecraft.", ["minecraft", "construcción"],
    { dificultad: "básica", pasos: ["Planea en papel", "Elige una paleta de bloques", "Agrega detalles"] }),
  c(13, "guía",    "Estrategias para vencer a los jefes más difíciles de Elden Ring.", ["elden ring", "jefes"],
    { dificultad: "avanzada", pasos: ["Estudia patrones", "Usa cenizas espirituales", "Mejora tu frasco"] }),
  c(14, "guía",    "Todos los secretos y atajos del mapa de Hallownest.", ["hollow knight", "mapa"],
    { dificultad: "intermedia", pasos: ["Compra el mapa a Cornifer", "Busca paredes falsas", "Usa el Ciervo"] }),
  c(15, "reseña",  "Hades II perfecciona la fórmula roguelike con más armas y bendiciones.", ["hades ii", "roguelike"],
    { nota_autor: 10, pros: ["Rejugabilidad", "Historia"], contras: ["Acceso anticipado"], horas_jugadas: 60 }),
  c(16, "guía",    "Qué agente elegir si apenas empiezas en Valorant.", ["valorant", "agentes", "principiantes"],
    { dificultad: "básica", pasos: ["Prueba a Sage", "Aprende un mapa", "Practica la puntería"] }),
  c(17, "noticia", "La comunidad de Stardew Valley comparte sus granjas más creativas.", ["stardew valley", "comunidad"],
    { fuente: "ConcernedApe", enlace: "https://www.stardewvalley.net" }),
  c(18, "reseña",  "Dos años después, Tears of the Kingdom sigue sorprendiendo.", ["zelda", "nintendo"],
    { nota_autor: 10, pros: ["Ultramano", "Mundo enorme"], contras: ["Rendimiento"], horas_jugadas: 150 }),
  c(19, "noticia", "Minecraft Education llega a más escuelas de Latinoamérica.", ["minecraft", "educación"],
    { fuente: "Mojang", enlace: "https://education.minecraft.net" }),
  c(20, "guía",    "Las armas más fuertes de la temporada y sus mejores accesorios.", ["call of duty", "armas"],
    { dificultad: "intermedia", pasos: ["Elige un rifle de asalto", "Equipa silenciador", "Ajusta la mira"] })
]);

const com = (art, usr, autor, texto, dias, likes) => ({
  articulo_id: NumberInt(art), usuario_id: NumberInt(usr), autor, texto,
  likes: NumberInt(likes), fecha: new Date(hoy.getTime() - dias * 86400000)
});

gg.comentarios.insertMany([
  com(1, 1, "Stephanie", "Me salvó la vida en Margit.", 20, 4),
  com(1, 3, "Ana", "Faltó mencionar las Lágrimas Larvales.", 18, 2),
  com(2, 4, "Luis", "Totalmente de acuerdo, juego del año.", 30, 6),
  com(5, 7, "Sofía", "La música de Hollow Knight es lo mejor.", 15, 3),
  com(5, 5, "María", "Gran reseña, la comparto.", 14, 1),
  com(7, 2, "Carlos", "Ya quiero probar la nueva arma.", 10, 5),
  com(7, 7, "Sofía", "Supergiant nunca falla.", 9, 2),
  com(9, 10, "Andrés", "El modo zombis por rondas era lo que faltaba.", 12, 3),
  com(12, 9, "Valeria", "Ya hice el castillo, quedó increíble.", 7, 2),
  com(15, 5, "María", "Coincido, es perfecto.", 5, 4),
  com(18, 4, "Luis", "Sigo descubriendo cosas nuevas.", 3, 1),
  com(20, 6, "Diego", "El rifle funciona muy bien con ese equipamiento.", 2, 2)
]);

gg.bitacora.insertMany([
  { usuario_id: NumberInt(1), accion: "inicio_sesion", detalle: { origen: "seed" }, fecha: hoy },
  { usuario_id: NumberInt(2), accion: "publicar_articulo", detalle: { articulo_id: 19 }, fecha: hoy },
  { usuario_id: NumberInt(7), accion: "comentar", detalle: { articulo_id: 7 }, fecha: hoy }
]);

// ---------------------------------------------------- VERIFICACIÓN ---
print("Colecciones: " + gg.getCollectionNames().sort().join(", "));
print("contenidos:  " + gg.contenidos.countDocuments());
print("comentarios: " + gg.comentarios.countDocuments());
print("bitacora:    " + gg.bitacora.countDocuments());
print("Índices de contenidos: " + gg.contenidos.getIndexes().map(i => i.name).join(", "));
