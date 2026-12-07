/* Módulo MagicMirror²: lista de personas con foto, nombre y puesto,
 * como en la foto de referencia ("Eric · Rank #65").
 * Copia esta carpeta en ~/MagicMirror/modules/MMM-Ranking
 */
Module.register("MMM-Ranking", {
	defaults: {
		titulo: "",
		personas: [
			{ nombre: "Eric", rango: 65, foto: "modules/MMM-Ranking/fotos/eric.jpg" }
		]
	},

	getStyles() {
		return ["MMM-Ranking.css"];
	},

	getDom() {
		const caja = document.createElement("div");
		caja.className = "ranking";

		for (const p of this.config.personas) {
			const fila = document.createElement("div");
			fila.className = "persona";

			const foto = document.createElement("img");
			foto.className = "avatar";
			foto.src = p.foto;
			foto.alt = "";

			const nombre = document.createElement("span");
			nombre.className = "nombre";
			nombre.textContent = p.nombre;

			const rango = document.createElement("div");
			rango.className = "rango";
			rango.textContent = `Rank #${p.rango}`;

			fila.append(foto, nombre, rango);
			caja.appendChild(fila);
		}
		return caja;
	}
});
