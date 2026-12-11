const MESES = [
    "Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio",
    "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre",
];
const FORMATO_INDICE = new Intl.NumberFormat("es-PE", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 4,
});

const estado = document.querySelector("#estado");
const anios = document.querySelector("#anios");
const resultados = document.querySelector("#resultados");
const mapa = document.querySelector("#mapa");
const resumenes = document.querySelector("#resumen-modalidades");
const leyenda = document.querySelector(".leyenda");
const estadoFiltro = document.querySelector("#estado-filtro");
let categoriaResaltada = null;

function validarRespuesta(datos) {
    if (
        !datos
        || !Array.isArray(datos.anios_incluidos)
        || datos.anios_incluidos.length === 0
        || !Array.isArray(datos.anios_excluidos)
        || !Array.isArray(datos.modalidades)
        || datos.modalidades.length === 0
    ) {
        throw new Error("La respuesta de estacionalidad está incompleta.");
    }
    if (
        !datos.anios_incluidos.every(Number.isInteger)
        || !datos.anios_excluidos.every(Number.isInteger)
    ) {
        throw new Error("La lista de años recibida no es válida.");
    }

    const nombres = new Set();
    for (const modalidad of datos.modalidades) {
        if (
            !modalidad
            || typeof modalidad.modalidad !== "string"
            || modalidad.modalidad.trim() === ""
            || nombres.has(modalidad.modalidad)
            || !Array.isArray(modalidad.indices)
            || modalidad.indices.length !== MESES.length
            || !modalidad.indices.every(
                (indice) => typeof indice === "number" && Number.isFinite(indice) && indice >= 0,
            )
        ) {
            throw new Error("La respuesta contiene datos incompletos o inválidos para una modalidad.");
        }
        nombres.add(modalidad.modalidad);
    }
}

function interpolarColor(inferior, superior, proporcion) {
    const peso = Math.min(1, Math.max(0, proporcion));
    const componentes = inferior.map((valor, indice) => (
        Math.round(valor + (superior[indice] - valor) * peso)
    ));
    return `rgb(${componentes.join(", ")})`;
}

function colorIndice(indice, minimo, maximo) {
    const neutro = [245, 245, 239];
    if (indice < 1) {
        const frio = [183, 218, 241];
        const rango = Math.max(1 - minimo, Number.EPSILON);
        return interpolarColor(neutro, frio, (1 - indice) / rango);
    }
    const calido = [238, 151, 104];
    const rango = Math.max(maximo - 1, Number.EPSILON);
    return interpolarColor(neutro, calido, (indice - 1) / rango);
}

function categoriaIndice(indiceRedondeado) {
    if (indiceRedondeado < 1) {
        return "bajo";
    }
    return indiceRedondeado > 1 ? "alto" : "igual";
}

function actualizarFiltro(categoria) {
    const celdas = [...mapa.querySelectorAll(".celda-indice")];
    const celdasCoincidentes = celdas.filter((celda) => {
        const indice = Number(celda.dataset.indice);
        return categoria === null || categoriaIndice(indice) === categoria;
    });

    for (const celda of celdas) {
        celda.classList.toggle(
            "atenuada",
            categoria !== null && categoriaIndice(Number(celda.dataset.indice)) !== categoria,
        );
    }
    for (const boton of leyenda.querySelectorAll(".leyenda-boton")) {
        const activo = categoria === null
            ? boton.dataset.categoria === "todas"
            : boton.dataset.categoria === categoria;
        boton.setAttribute("aria-pressed", String(activo));
    }

    const cantidad = celdasCoincidentes.length;
    if (categoria === "igual" && cantidad === 0) {
        estadoFiltro.textContent = "No hay celdas con índice igual a 1";
    } else if (categoria === "bajo") {
        estadoFiltro.textContent = `${cantidad} celda${cantidad === 1 ? "" : "s"} por debajo de 1`;
    } else if (categoria === "igual") {
        estadoFiltro.textContent = `${cantidad} celda${cantidad === 1 ? "" : "s"} con índice igual a 1`;
    } else if (categoria === "alto") {
        estadoFiltro.textContent = `${cantidad} celda${cantidad === 1 ? "" : "s"} por encima de 1`;
    } else {
        estadoFiltro.textContent = `${cantidad} celda${cantidad === 1 ? "" : "s"} en total`;
    }
}

function renderizar(datos) {
    const todosLosIndices = datos.modalidades.flatMap((modalidad) => modalidad.indices);
    const minimo = Math.min(1, ...todosLosIndices);
    const maximo = Math.max(1, ...todosLosIndices);

    const encabezado = document.createElement("div");
    encabezado.className = "fila encabezado-mapa";
    encabezado.setAttribute("role", "row");
    const tituloModalidad = document.createElement("strong");
    tituloModalidad.className = "nombre-modalidad";
    tituloModalidad.textContent = "Modalidad";
    encabezado.append(tituloModalidad);
    for (const mes of MESES) {
        const celda = document.createElement("span");
        celda.className = "nombre-mes";
        celda.setAttribute("role", "columnheader");
        celda.textContent = mes;
        encabezado.append(celda);
    }
    mapa.append(encabezado);

    const filasResumen = [];
    for (const modalidad of datos.modalidades) {
        const fila = document.createElement("div");
        fila.className = "fila";
        fila.setAttribute("role", "row");
        const nombre = document.createElement("strong");
        nombre.className = "nombre-modalidad";
        nombre.setAttribute("role", "rowheader");
        nombre.textContent = modalidad.modalidad;
        fila.append(nombre);

        modalidad.indices.forEach((indice, posicion) => {
            const celda = document.createElement("span");
            const valor = FORMATO_INDICE.format(indice);
            const indiceRedondeado = Number(indice.toFixed(4));
            celda.className = "celda-indice";
            celda.dataset.indice = indiceRedondeado.toFixed(4);
            celda.dataset.categoria = categoriaIndice(indiceRedondeado);
            celda.setAttribute("role", "gridcell");
            celda.textContent = valor;
            celda.title = `${modalidad.modalidad}, ${MESES[posicion]}: ${valor}`;
            celda.setAttribute("aria-label", celda.title);
            celda.style.backgroundColor = colorIndice(indice, minimo, maximo);
            celda.style.color = indice >= 1.65 ? "#54220f" : "#17314f";
            fila.append(celda);
        });
        mapa.append(fila);

        const mesesAltos = modalidad.indices
            .map((indice, posicion) => ({ indice, posicion }))
            .sort((a, b) => b.indice - a.indice || a.posicion - b.posicion)
            .slice(0, 2);
        filasResumen.push({
            modalidad: modalidad.modalidad,
            meses: mesesAltos,
        });
    }

    resumenes.replaceChildren();
    for (const resumen of filasResumen) {
        const item = document.createElement("li");
        const detalle = resumen.meses
            .map(({ indice, posicion }) => `${MESES[posicion]} (${FORMATO_INDICE.format(indice)})`)
            .join(" y ");
        item.textContent = `${resumen.modalidad}: ${detalle}`;
        resumenes.append(item);
    }

    const incluidos = datos.anios_incluidos.join(", ");
    const excluidos = datos.anios_excluidos.length
        ? ` Se excluyeron los años incompletos: ${datos.anios_excluidos.join(", ")}.`
        : " No se identificaron años incompletos.";
    anios.textContent = `Años completos incluidos: ${incluidos}.${excluidos}`;
    anios.hidden = false;
    resultados.hidden = false;
    estado.textContent = "";
    estado.hidden = true;

    leyenda.addEventListener("click", (evento) => {
        if (!(evento.target instanceof Element)) {
            return;
        }
        const boton = evento.target.closest(".leyenda-boton");
        if (!(boton instanceof HTMLButtonElement) || !leyenda.contains(boton)) {
            return;
        }

        const categoria = boton.dataset.categoria;
        if (categoria === "todas") {
            categoriaResaltada = null;
        } else if (categoria === categoriaResaltada) {
            categoriaResaltada = null;
        } else if (["bajo", "igual", "alto"].includes(categoria)) {
            categoriaResaltada = categoria;
        } else {
            return;
        }
        actualizarFiltro(categoriaResaltada);
    });
    actualizarFiltro(null);
}

async function cargarEstacionalidad() {
    try {
        let respuesta;
        try {
            respuesta = await fetch("/estacionalidad");
        } catch {
            throw new Error("No se pudo conectar con el servicio de estacionalidad.");
        }
        let datos;
        try {
            datos = await respuesta.json();
        } catch {
            throw new Error("El servidor devolvió una respuesta que no se pudo leer.");
        }
        if (!respuesta.ok) {
            const detalle = typeof datos?.detail === "string"
                ? datos.detail
                : `No se pudo cargar la estacionalidad (HTTP ${respuesta.status}).`;
            throw new Error(detalle);
        }
        validarRespuesta(datos);
        renderizar(datos);
    } catch (error) {
        estado.dataset.tipo = "error";
        estado.textContent = error instanceof Error
            ? error.message
            : "No se pudo cargar la estacionalidad.";
    }
}

cargarEstacionalidad();
