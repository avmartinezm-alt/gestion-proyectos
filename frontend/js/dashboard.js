import { getDashboardData } from "./api.js";

const estadoDashboard = document.querySelector("#dashboard-status");
const botonActualizar = document.querySelector("#refresh-dashboard");
const selectorAnio = document.querySelector("#year-filter");
const rangoAnios = document.querySelector("#range-years");
const paleta = [
    "#187d80",
    "#e7a83e",
    "#4169a1",
    "#9b5b8f",
    "#65a66a",
    "#d66c4e",
    "#6c7d91",
];
const mesesAbreviados = [
    "ene", "feb", "mar", "abr", "may", "jun",
    "jul", "ago", "sep", "oct", "nov", "dic",
];
const kpis = [
    {
        card: document.querySelector("#card-total"),
        value: document.querySelector("#kpi-total"),
        detail: document.querySelector("#kpi-total-contexto"),
    },
    {
        card: document.querySelector("#card-modalidad"),
        value: document.querySelector("#kpi-modalidad-principal"),
        detail: document.querySelector("#kpi-modalidad-general"),
    },
    {
        card: document.querySelector("#card-mes"),
        value: document.querySelector("#kpi-mes-maximo"),
        detail: document.querySelector("#kpi-mes-general"),
    },
    {
        card: document.querySelector("#card-anio"),
        value: document.querySelector("#kpi-anio-maximo"),
        detail: document.querySelector("#kpi-anio-contexto"),
    },
];
const panelesGrafico = [
    ["chart-modalidad-dona", "status-modalidad-dona", "donut-summary"],
    ["chart-anual", "status-anual", "year-pie-summary"],
    ["chart-modalidad-barras", "status-modalidad-barras"],
    ["chart-mensual", "status-tendencia", "trend-summary"],
    ["chart-variacion", "status-variacion", "variation-summary"],
];
let graficos = [];

function mostrarEstado(mensaje, tipo = "") {
    estadoDashboard.textContent = mensaje;
    if (tipo) {
        estadoDashboard.dataset.tipo = tipo;
    } else {
        delete estadoDashboard.dataset.tipo;
    }
}

function errorMensaje(error) {
    return error instanceof Error ? error.message : "Error inesperado al mostrar los datos.";
}

function exigirObjeto(valor, nombre) {
    if (!valor || typeof valor !== "object" || Array.isArray(valor)) {
        throw new Error(`Falta el objeto ${nombre} en la respuesta.`);
    }
    return valor;
}

function exigirTexto(valor, nombre) {
    if (typeof valor !== "string" || valor.trim() === "") {
        throw new Error(`Falta el campo ${nombre} en la respuesta.`);
    }
    return valor;
}

function exigirEntero(valor, nombre, minimo = 0) {
    if (!Number.isInteger(valor) || valor < minimo) {
        throw new Error(`El campo ${nombre} no contiene un entero válido.`);
    }
    return valor;
}

function exigirPorcentaje(valor, nombre) {
    if (!Number.isFinite(valor) || valor < 0 || valor > 100) {
        throw new Error(`El campo ${nombre} no contiene un porcentaje válido.`);
    }
    return valor;
}

function formatearEntero(valor) {
    return valor.toLocaleString("es-PE");
}

function formatearPorcentaje(valor) {
    return `${valor.toLocaleString("es-PE", { maximumFractionDigits: 2 })}%`;
}

function validarRespuestaBase(datos) {
    if (!datos || typeof datos !== "object" || Array.isArray(datos)) {
        throw new Error("La respuesta de /dashboard no tiene un formato válido.");
    }

    if (
        !Array.isArray(datos.anios_disponibles) ||
        datos.anios_disponibles.length === 0 ||
        datos.anios_disponibles.some((anio) => !Number.isInteger(anio)) ||
        new Set(datos.anios_disponibles).size !== datos.anios_disponibles.length
    ) {
        throw new Error("La respuesta no contiene años cargados válidos.");
    }

    const rango = exigirObjeto(datos.rango_anios, "rango_anios");
    const anios = [...datos.anios_disponibles].sort((a, b) => a - b);
    if (
        rango.desde !== anios[0] ||
        rango.hasta !== anios[anios.length - 1]
    ) {
        throw new Error("El rango de años cargados no coincide con los años disponibles.");
    }

    const anioSolicitado = selectorAnio.value ? Number(selectorAnio.value) : null;
    if (
        datos.anio_seleccionado !== anioSolicitado ||
        (anioSolicitado !== null && !datos.anios_disponibles.includes(anioSolicitado))
    ) {
        throw new Error("La respuesta no corresponde al año seleccionado.");
    }
}

function prepararSelector(datos) {
    const anios = [...datos.anios_disponibles].sort((a, b) => a - b);
    selectorAnio.replaceChildren(new Option("Todos los años", ""));
    for (const anio of anios) {
        selectorAnio.append(new Option(String(anio), String(anio)));
    }
    selectorAnio.value =
        datos.anio_seleccionado === null ? "" : String(datos.anio_seleccionado);
    rangoAnios.textContent = `Años cargados: ${datos.rango_anios.desde} - ${datos.rango_anios.hasta}`;
}

function renderizarKpi(kpi, render) {
    kpi.card.removeAttribute("data-error");
    kpi.value.textContent = "";
    kpi.detail.textContent = "";
    try {
        const resultado = render();
        kpi.value.textContent = resultado.valor;
        kpi.detail.textContent = resultado.detalle;
    } catch (error) {
        kpi.card.dataset.error = "true";
        kpi.value.textContent = "Error";
        kpi.detail.textContent = errorMensaje(error);
    }
}

function renderizarKpis(datos) {
    const anio = datos.anio_seleccionado;

    renderizarKpi(kpis[0], () => {
        const total = exigirEntero(datos.total_denuncias, "total_denuncias");
        const general = exigirEntero(datos.total_general, "total_general");
        return {
            valor: formatearEntero(total),
            detalle: anio === null
                ? "Total general"
                : `Año ${anio} · General: ${formatearEntero(general)}`,
        };
    });

    renderizarKpi(kpis[1], () => {
        const principal = exigirObjeto(datos.modalidad_principal, "modalidad_principal");
        const modalidad = exigirTexto(principal.modalidad, "modalidad_principal.modalidad");
        const porcentaje = exigirPorcentaje(
            principal.porcentaje,
            "modalidad_principal.porcentaje",
        );
        const detalle = anio === null
            ? "Todos los años"
            : (() => {
                const general = exigirObjeto(
                    datos.modalidad_principal_general,
                    "modalidad_principal_general",
                );
                const generalNombre = exigirTexto(
                    general.modalidad,
                    "modalidad_principal_general.modalidad",
                );
                const generalPorcentaje = exigirPorcentaje(
                    general.porcentaje,
                    "modalidad_principal_general.porcentaje",
                );
                return `General: ${generalNombre} (${formatearPorcentaje(generalPorcentaje)})`;
            })();
        return {
            valor: `${modalidad} (${formatearPorcentaje(porcentaje)})`,
            detalle,
        };
    });

    renderizarKpi(kpis[2], () => {
        const maximo = exigirObjeto(datos.mes_mas_denuncias, "mes_mas_denuncias");
        const nombreMes = exigirTexto(maximo.nombre_mes, "mes_mas_denuncias.nombre_mes");
        const anioMes = exigirEntero(maximo.anio, "mes_mas_denuncias.anio", 1);
        const total = exigirEntero(maximo.total, "mes_mas_denuncias.total");
        const detalle = anio === null
            ? `${formatearEntero(total)} denuncias`
            : (() => {
                const general = exigirObjeto(
                    datos.mes_mas_denuncias_general,
                    "mes_mas_denuncias_general",
                );
                const generalNombre = exigirTexto(
                    general.nombre_mes,
                    "mes_mas_denuncias_general.nombre_mes",
                );
                const generalAnio = exigirEntero(
                    general.anio,
                    "mes_mas_denuncias_general.anio",
                    1,
                );
                const generalTotal = exigirEntero(
                    general.total,
                    "mes_mas_denuncias_general.total",
                );
                return `General: ${generalNombre} ${generalAnio} · ${formatearEntero(generalTotal)}`;
            })();
        return { valor: `${nombreMes} ${anioMes}`, detalle };
    });

    renderizarKpi(kpis[3], () => {
        const maximo = exigirObjeto(datos.anio_mas_denuncias, "anio_mas_denuncias");
        const anioMaximo = exigirEntero(maximo.anio, "anio_mas_denuncias.anio", 1);
        const total = exigirEntero(maximo.total, "anio_mas_denuncias.total");
        return {
            valor: String(anioMaximo),
            detalle: `${formatearEntero(total)} denuncias`,
        };
    });
}

function limpiarGraficoAnterior() {
    for (const grafico of graficos) {
        grafico.destroy();
    }
    graficos = [];
}

function limpiarPaneles() {
    for (const [canvasId, statusId, summaryId] of panelesGrafico) {
        const canvas = document.getElementById(canvasId);
        const status = document.getElementById(statusId);
        canvas.hidden = false;
        status.textContent = "";
        if (summaryId) {
            document.getElementById(summaryId).textContent = "";
        }
    }
    document.getElementById("heatmap").replaceChildren();
    document.getElementById("heatmap-legend").replaceChildren();
    document.getElementById("status-heatmap").textContent = "";
    document.getElementById("heatmap-summary").textContent = "";
    document.getElementById("donut-summary").textContent = "";
}

function crearGrafico(id, configuracion) {
    if (typeof Chart === "undefined") {
        throw new Error("No se pudo cargar Chart.js para dibujar los indicadores.");
    }
    const lienzo = document.getElementById(id);
    lienzo.hidden = false;
    const grafico = new Chart(lienzo, configuracion);
    graficos.push(grafico);
    return grafico;
}

function mostrarErrorGrafico(canvasId, statusId, error) {
    document.getElementById(canvasId).hidden = true;
    document.getElementById(statusId).textContent = `Error: ${errorMensaje(error)}`;
}

function renderizarGrafico(canvasId, statusId, render) {
    try {
        render();
    } catch (error) {
        mostrarErrorGrafico(canvasId, statusId, error);
    }
}

function validarModalidades(filas, totalEsperado) {
    if (!Array.isArray(filas) || filas.length === 0) {
        throw new Error("No hay datos por modalidad para mostrar.");
    }
    const nombres = new Set();
    let suma = 0;
    for (const fila of filas) {
        exigirObjeto(fila, "por_modalidad");
        const nombre = exigirTexto(fila.modalidad, "por_modalidad.modalidad");
        const total = exigirEntero(fila.total, `total de ${nombre}`);
        exigirPorcentaje(fila.porcentaje, `porcentaje de ${nombre}`);
        if (nombres.has(nombre)) {
            throw new Error(`La modalidad ${nombre} aparece más de una vez.`);
        }
        nombres.add(nombre);
        suma += total;
    }
    if (Number.isInteger(totalEsperado) && suma !== totalEsperado) {
        throw new Error("Los totales por modalidad no coinciden con el total consultado.");
    }
    return filas;
}

function validarModalidadPrincipal(principal, filas) {
    const modalidad = exigirObjeto(principal, "modalidad_principal");
    const nombre = exigirTexto(modalidad.modalidad, "modalidad_principal.modalidad");
    const total = exigirEntero(modalidad.total, "modalidad_principal.total");
    const porcentaje = exigirPorcentaje(
        modalidad.porcentaje,
        "modalidad_principal.porcentaje",
    );
    if (
        !filas.some(
            (fila) =>
                fila.modalidad === nombre &&
                fila.total === total &&
                fila.porcentaje === porcentaje,
        )
    ) {
        throw new Error("La modalidad principal no coincide con el desglose por modalidad.");
    }
    return { nombre, total, porcentaje };
}

function renderizarDona(datos) {
    const filas = validarModalidades(datos.por_modalidad, datos.total_denuncias);
    const principal = validarModalidadPrincipal(datos.modalidad_principal, filas);
    document.getElementById("donut-summary").textContent =
        `${principal.nombre}: ${formatearPorcentaje(principal.porcentaje)} ` +
        `(${formatearEntero(principal.total)} denuncias).`;

    const etiquetaCentro = formatearPorcentaje(principal.porcentaje);
    const pluginCentro = {
        id: "etiquetaCentroModalidad",
        afterDraw(grafico) {
            const area = grafico.chartArea;
            if (!area) {
                return;
            }
            const contexto = grafico.ctx;
            contexto.save();
            contexto.textAlign = "center";
            contexto.textBaseline = "middle";
            contexto.fillStyle = "#102b50";
            contexto.font = "700 1.25rem system-ui, sans-serif";
            contexto.fillText(
                etiquetaCentro,
                (area.left + area.right) / 2,
                (area.top + area.bottom) / 2,
            );
            contexto.restore();
        },
    };

    crearGrafico("chart-modalidad-dona", {
        type: "doughnut",
        data: {
            labels: filas.map((fila) => fila.modalidad),
            datasets: [{
                data: filas.map((fila) => fila.total),
                backgroundColor: filas.map((_, indice) => paleta[indice % paleta.length]),
                borderColor: "#fff",
                borderWidth: 2,
                hoverOffset: 6,
            }],
        },
        plugins: [pluginCentro],
        options: {
            responsive: true,
            maintainAspectRatio: false,
            cutout: "68%",
            plugins: {
                legend: { position: "bottom", labels: { color: "#172033", usePointStyle: true } },
                tooltip: {
                    callbacks: {
                        label(contexto) {
                            const fila = filas[contexto.dataIndex];
                            return `${fila.modalidad}: ${formatearEntero(fila.total)} ` +
                                `(${formatearPorcentaje(fila.porcentaje)})`;
                        },
                    },
                },
            },
        },
    });
}

function validarTotalesAnuales(datos) {
    if (!Array.isArray(datos.total_por_anio) || datos.total_por_anio.length === 0) {
        throw new Error("La respuesta no contiene totales por año.");
    }
    const vistos = new Set();
    const filas = datos.total_por_anio.map((fila) => {
        exigirObjeto(fila, "total_por_anio");
        const anio = exigirEntero(fila.anio, "total_por_anio.anio", 1);
        const total = exigirEntero(fila.total, `total de ${anio}`);
        if (vistos.has(anio)) {
            throw new Error(`El año ${anio} aparece más de una vez en los totales.`);
        }
        vistos.add(anio);
        return { anio, total };
    }).sort((a, b) => a.anio - b.anio);
    const totalGeneral = exigirEntero(datos.total_general, "total_general");
    if (filas.reduce((suma, fila) => suma + fila.total, 0) !== totalGeneral) {
        throw new Error("Los totales anuales no coinciden con total_general.");
    }
    return { filas, totalGeneral };
}

function renderizarParticipacionAnual(datos) {
    const { filas, totalGeneral } = validarTotalesAnuales(datos);
    if (totalGeneral === 0) {
        throw new Error("No se puede calcular la participación porque total_general es 0.");
    }
    document.getElementById("year-pie-summary").textContent =
        `${filas.length} años con datos · total general: ${formatearEntero(totalGeneral)}.`;
    crearGrafico("chart-anual", {
        type: "pie",
        data: {
            labels: filas.map((fila) => String(fila.anio)),
            datasets: [{
                data: filas.map((fila) => fila.total),
                backgroundColor: filas.map((_, indice) => paleta[indice % paleta.length]),
                borderColor: "#fff",
                borderWidth: 2,
            }],
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: { position: "bottom", labels: { color: "#172033", usePointStyle: true } },
                tooltip: {
                    callbacks: {
                        label(contexto) {
                            const total = filas[contexto.dataIndex].total;
                            const participacion = total / totalGeneral * 100;
                            return `${contexto.label}: ${formatearEntero(total)} ` +
                                `(${formatearPorcentaje(participacion)})`;
                        },
                    },
                },
            },
        },
    });
}

function renderizarBarrasModalidad(datos) {
    const filas = validarModalidades(datos.por_modalidad, datos.total_denuncias);
    crearGrafico("chart-modalidad-barras", {
        type: "bar",
        data: {
            labels: filas.map(
                (fila) => `${fila.modalidad} (${formatearPorcentaje(fila.porcentaje)})`,
            ),
            datasets: [{
                label: "Denuncias",
                data: filas.map((fila) => fila.total),
                backgroundColor: filas.map((_, indice) => paleta[indice % paleta.length]),
                borderRadius: 5,
            }],
        },
        options: {
            indexAxis: "y",
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: { display: false },
                tooltip: {
                    callbacks: {
                        label(contexto) {
                            return `${formatearEntero(contexto.raw)} denuncias`;
                        },
                    },
                },
            },
            scales: {
                x: {
                    beginAtZero: true,
                    ticks: { color: "#394b60", precision: 0 },
                    grid: { color: "#e5ebf2" },
                },
                y: {
                    ticks: { color: "#172033" },
                    grid: { display: false },
                },
            },
        },
    });
}

function obtenerMeses(datos) {
    if (!Array.isArray(datos.por_mes) || datos.por_mes.length === 0) {
        throw new Error("La respuesta no contiene meses para analizar.");
    }
    const claves = new Set();
    const filas = datos.por_mes.map((fila) => {
        exigirObjeto(fila, "por_mes");
        const anio = exigirEntero(fila.anio, "por_mes.anio", 1);
        const mes = exigirEntero(fila.mes, "por_mes.mes", 1);
        if (mes > 12) {
            throw new Error(`El mes ${mes} no está entre 1 y 12.`);
        }
        const nombreMes = exigirTexto(fila.nombre_mes, `nombre_mes de ${anio}-${mes}`);
        const total = exigirEntero(fila.total, `total de ${anio}-${mes}`);
        const clave = `${anio}-${mes}`;
        if (claves.has(clave)) {
            throw new Error(`La combinación ${clave} aparece más de una vez en por_mes.`);
        }
        claves.add(clave);
        return { anio, mes, nombreMes, total };
    }).sort((a, b) => a.anio - b.anio || a.mes - b.mes);
    return filas;
}

function claveTiempo(anio, mes) {
    return anio * 12 + mes - 1;
}

function construirTendencia(filas, anioSeleccionado, rangoAnios) {
    const porTiempo = new Map(
        filas.map((fila) => [claveTiempo(fila.anio, fila.mes), fila]),
    );
    const primerTiempo = claveTiempo(rangoAnios.desde, 1);
    const ultimoTiempo = claveTiempo(rangoAnios.hasta, 12);
    const tiempos = [];
    for (let tiempo = primerTiempo; tiempo <= ultimoTiempo; tiempo += 1) {
        tiempos.push(tiempo);
    }

    const mediaMovil = tiempos.map((tiempo, indice) => {
        if (indice < 2) {
            return null;
        }
        const ventana = tiempos.slice(indice - 2, indice + 1).map((instante) => porTiempo.get(instante));
        if (ventana.some((fila) => !fila)) {
            return null;
        }
        return ventana.reduce((suma, fila) => suma + fila.total, 0) / ventana.length;
    });
    const puntos = filas.map((fila) => ({
        x: claveTiempo(fila.anio, fila.mes),
        y: fila.total,
    }));
    const promedioX = puntos.reduce((suma, punto) => suma + punto.x, 0) / puntos.length;
    const promedioY = puntos.reduce((suma, punto) => suma + punto.y, 0) / puntos.length;
    const denominador = puntos.reduce(
        (suma, punto) => suma + (punto.x - promedioX) ** 2,
        0,
    );
    if (denominador === 0) {
        throw new Error("No hay meses distintos suficientes para calcular la regresión.");
    }
    const pendiente = puntos.reduce(
        (suma, punto) => suma + (punto.x - promedioX) * (punto.y - promedioY),
        0,
    ) / denominador;
    const valoresRegresion = tiempos.map((tiempo) => (
        porTiempo.has(tiempo) ? promedioY + pendiente * (tiempo - promedioX) : null
    ));
    const filasPorTiempo = tiempos.map((tiempo) => porTiempo.get(tiempo) ?? null);
    const etiquetas = tiempos.map((tiempo, indice) => {
        const fila = filasPorTiempo[indice];
        const anio = Math.floor(tiempo / 12);
        const mes = tiempo % 12 + 1;
        const nombre = fila
            ? fila.nombreMes
            : new Intl.DateTimeFormat("es-PE", { month: "short" })
                .format(new Date(2000, mes - 1, 1))
                .replace(".", "");
        return `${nombre} ${anio}`;
    });
    const puntosMedia = mediaMovil.filter((valor) => valor !== null).length;
    const mesesAusentes = tiempos.length - filas.length;
    const tendencia = {
        puntos: filas,
        tiempos,
        filasPorTiempo,
        etiquetas,
        valores: tiempos.map((tiempo) => porTiempo.get(tiempo)?.total ?? null),
        mediaMovil,
        valoresRegresion,
        pendiente,
        puntosMedia,
        mesesAusentes,
    };

    const seleccionado = anioSeleccionado === null
        ? "Se muestran todos los años."
        : `Año ${anioSeleccionado} resaltado.`;
    document.getElementById("trend-summary").textContent =
        `${filas.length} meses con dato; ${mesesAusentes} meses ausentes omitidos. ` +
        `Media móvil: ${puntosMedia} resultados de tres meses consecutivos. ` +
        `Pendiente lineal: ${pendiente.toLocaleString("es-PE", { maximumFractionDigits: 2 })} ` +
        `denuncias por mes. ${seleccionado}`;
    return tendencia;
}

function renderizarTendencia(datos) {
    const filas = obtenerMeses(datos);
    const tendencia = construirTendencia(
        filas,
        datos.anio_seleccionado,
        datos.rango_anios,
    );
    const coloresPuntos = tendencia.filasPorTiempo.map((fila) => (
        fila && datos.anio_seleccionado !== null && fila.anio === datos.anio_seleccionado
            ? "#e7a83e"
            : "#187d80"
    ));
    const radios = tendencia.filasPorTiempo.map((fila) => (
        fila && datos.anio_seleccionado !== null && fila.anio === datos.anio_seleccionado
            ? 5
            : fila ? 2.5 : 0
    ));
    crearGrafico("chart-mensual", {
        type: "line",
        data: {
            labels: tendencia.etiquetas,
            datasets: [
                {
                    label: "Denuncias mensuales",
                    data: tendencia.valores,
                    borderColor: "#187d80",
                    backgroundColor: "#187d80",
                    pointBackgroundColor: coloresPuntos,
                    pointBorderColor: coloresPuntos,
                    pointRadius: radios,
                    pointHoverRadius: 6,
                    borderWidth: 2,
                    tension: 0.18,
                    spanGaps: false,
                },
                {
                    label: "Media móvil (3 meses consecutivos)",
                    data: tendencia.mediaMovil,
                    borderColor: "#e7a83e",
                    backgroundColor: "#e7a83e",
                    pointRadius: 0,
                    borderWidth: 2,
                    tension: 0.15,
                    spanGaps: false,
                },
                {
                    label: "Regresión lineal",
                    data: tendencia.valoresRegresion,
                    borderColor: "#6c7d91",
                    backgroundColor: "#6c7d91",
                    pointRadius: 0,
                    borderWidth: 2,
                    borderDash: [6, 5],
                    tension: 0,
                    spanGaps: false,
                },
            ],
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            interaction: { intersect: false, mode: "index" },
            plugins: {
                legend: { position: "bottom", labels: { color: "#172033", usePointStyle: true } },
                tooltip: {
                    callbacks: {
                        label(contexto) {
                            if (contexto.raw === null) {
                                return `${contexto.dataset.label}: sin dato`;
                            }
                            return `${contexto.dataset.label}: ` +
                                `${formatearEntero(Math.round(contexto.raw))} denuncias`;
                        },
                    },
                },
            },
            scales: {
                x: {
                    ticks: { color: "#394b60", maxTicksLimit: 14, maxRotation: 0 },
                    grid: { display: false },
                },
                y: {
                    beginAtZero: true,
                    ticks: { color: "#394b60", precision: 0 },
                    grid: { color: "#e5ebf2" },
                },
            },
        },
    });
}

function construirVariaciones(filas, anioSeleccionado) {
    const porAnioMes = new Map(
        filas.map((fila) => [`${fila.anio}-${fila.mes}`, fila]),
    );
    const aniosPresentes = [...new Set(filas.map((fila) => fila.anio))].sort((a, b) => a - b);
    const aniosObjetivo = anioSeleccionado === null ? aniosPresentes : [anioSeleccionado];
    const variaciones = [];
    const comparacionesOmitidas = [];

    for (const anio of aniosObjetivo) {
        const anioAnterior = anio - 1;
        const tieneAnterior = aniosPresentes.includes(anioAnterior);
        if (!tieneAnterior) {
            comparacionesOmitidas.push(
                `${anio} vs. ${anioAnterior}: no hay datos del año anterior`,
            );
            continue;
        }
        for (let mes = 1; mes <= 12; mes += 1) {
            const actual = porAnioMes.get(`${anio}-${mes}`);
            const anterior = porAnioMes.get(`${anioAnterior}-${mes}`);
            if (!actual || !anterior) {
                comparacionesOmitidas.push(`${mesesAbreviados[mes - 1]} ${anio}: sin dato comparable`);
                continue;
            }
            if (anterior.total === 0) {
                throw new Error(
                    `No se puede calcular la variación de ${mesesAbreviados[mes - 1]} ` +
                    `${anio} porque el total de ${anioAnterior} es 0.`,
                );
            }
            variaciones.push({
                anio,
                anioAnterior,
                mes,
                nombreMes: actual.nombreMes,
                totalActual: actual.total,
                totalAnterior: anterior.total,
                porcentaje: (actual.total - anterior.total) / anterior.total * 100,
            });
        }
    }
    return { variaciones, comparacionesOmitidas };
}

function renderizarVariaciones(datos) {
    const filas = obtenerMeses(datos);
    const resultado = construirVariaciones(filas, datos.anio_seleccionado);
    if (resultado.variaciones.length === 0) {
        const anio = datos.anio_seleccionado;
        throw new Error(
            `No hay meses comparables para ${anio}; se necesita el año ${anio - 1}.`,
        );
    }

    const pares = new Map();
    for (const fila of resultado.variaciones) {
        const par = `${fila.anio} vs. ${fila.anioAnterior}`;
        pares.set(par, (pares.get(par) ?? 0) + 1);
    }
    const textoPares = [...pares.entries()]
        .map(([par, cantidad]) => `${par}: ${cantidad} meses`)
        .join("; ");
    const textoOmitido = resultado.comparacionesOmitidas.length
        ? ` No calculados: ${resultado.comparacionesOmitidas.join(", ")}.`
        : "";
    document.getElementById("variation-summary").textContent =
        `${resultado.variaciones.length} comparaciones · ${textoPares}.${textoOmitido}`;

    crearGrafico("chart-variacion", {
        type: "bar",
        data: {
            labels: resultado.variaciones.map(
                (fila) => `${fila.nombreMes} ${fila.anio}`,
            ),
            datasets: [{
                label: "Variación interanual",
                data: resultado.variaciones.map((fila) => fila.porcentaje),
                backgroundColor: resultado.variaciones.map(
                    (fila) => fila.porcentaje >= 0 ? "#187d80" : "#d66c4e",
                ),
                borderRadius: 3,
            }],
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: { display: false },
                tooltip: {
                    callbacks: {
                        label(contexto) {
                            const fila = resultado.variaciones[contexto.dataIndex];
                            return `${fila.anio} vs. ${fila.anioAnterior}: ` +
                                `${formatearPorcentaje(fila.porcentaje)} ` +
                                `(${formatearEntero(fila.totalAnterior)} → ` +
                                `${formatearEntero(fila.totalActual)})`;
                        },
                    },
                },
            },
            scales: {
                x: {
                    ticks: { color: "#394b60", maxRotation: 65, minRotation: 35 },
                    grid: { display: false },
                },
                y: {
                    ticks: {
                        color: "#394b60",
                        callback(valor) {
                            return `${valor}%`;
                        },
                    },
                    grid: { color: "#e5ebf2" },
                },
            },
        },
    });
}

function interpolarColor(valor, minimo, maximo) {
    const inicio = [255, 255, 255];
    const fin = [24, 125, 128];
    const proporcion = minimo === maximo ? 1 : (valor - minimo) / (maximo - minimo);
    const canales = inicio.map((canal, indice) =>
        Math.round(canal + (fin[indice] - canal) * proporcion),
    );
    return `rgb(${canales.join(", ")})`;
}

function crearCeldaHeatmap(fila, anio, mes, minimo, maximo) {
    const celda = document.createElement("span");
    celda.className = "heatmap-cell";
    celda.setAttribute("role", "gridcell");
    if (!fila) {
        celda.dataset.missing = "true";
        celda.setAttribute("aria-label", `${mesesAbreviados[mes - 1]} ${anio}: sin dato`);
        celda.title = `${mesesAbreviados[mes - 1]} ${anio}: sin dato`;
        return celda;
    }
    const valor = formatearEntero(fila.total);
    const texto = `${fila.nombreMes} ${anio}: ${valor} denuncias`;
    celda.style.setProperty("--heat-color", interpolarColor(fila.total, minimo, maximo));
    celda.setAttribute("aria-label", texto);
    celda.title = texto;
    return celda;
}

function renderizarHeatmap(datos) {
    const filas = obtenerMeses(datos);
    const mapa = new Map(filas.map((fila) => [`${fila.anio}-${fila.mes}`, fila]));
    const anioInicial = filas[0].anio;
    const anioFinal = filas[filas.length - 1].anio;
    const minimo = Math.min(...filas.map((fila) => fila.total));
    const maximo = Math.max(...filas.map((fila) => fila.total));
    const heatmap = document.getElementById("heatmap");
    heatmap.setAttribute("role", "grid");

    const encabezado = document.createElement("div");
    encabezado.className = "heatmap-head";
    encabezado.setAttribute("role", "row");
    const celdaVacia = document.createElement("span");
    celdaVacia.setAttribute("aria-hidden", "true");
    encabezado.append(celdaVacia);
    for (let mes = 1; mes <= 12; mes += 1) {
        const etiqueta = document.createElement("span");
        etiqueta.className = "heatmap-month";
        etiqueta.setAttribute("role", "columnheader");
        etiqueta.title = mesesAbreviados[mes - 1];
        etiqueta.textContent = mesesAbreviados[mes - 1];
        encabezado.append(etiqueta);
    }
    heatmap.append(encabezado);

    for (let anio = anioInicial; anio <= anioFinal; anio += 1) {
        const fila = document.createElement("div");
        fila.className = "heatmap-row";
        fila.setAttribute("role", "row");
        const etiquetaAnio = document.createElement("span");
        etiquetaAnio.className = "heatmap-year";
        etiquetaAnio.setAttribute("role", "rowheader");
        etiquetaAnio.textContent = String(anio);
        fila.append(etiquetaAnio);
        for (let mes = 1; mes <= 12; mes += 1) {
            fila.append(
                crearCeldaHeatmap(mapa.get(`${anio}-${mes}`), anio, mes, minimo, maximo),
            );
        }
        heatmap.append(fila);
    }

    const celdasPosibles = (anioFinal - anioInicial + 1) * 12;
    document.getElementById("heatmap-summary").textContent =
        `${filas.length} meses con dato · ${celdasPosibles - filas.length} celdas vacías.`;
    const leyenda = document.getElementById("heatmap-legend");
    const escala = document.createElement("span");
    escala.className = "heatmap-legend-scale";
    escala.setAttribute("aria-hidden", "true");
    escala.style.backgroundImage = "linear-gradient(to right, #fff, #187d80)";
    const minimoTexto = document.createElement("span");
    minimoTexto.textContent = formatearEntero(minimo);
    minimoTexto.setAttribute("aria-label", `Mínimo: ${formatearEntero(minimo)} denuncias`);
    const maximoTexto = document.createElement("span");
    maximoTexto.textContent = formatearEntero(maximo);
    maximoTexto.setAttribute("aria-label", `Máximo: ${formatearEntero(maximo)} denuncias`);
    leyenda.append(minimoTexto, escala, maximoTexto);
}

function limpiarDashboardPorError(error) {
    limpiarGraficoAnterior();
    limpiarPaneles();
    rangoAnios.textContent = "";
    for (const kpi of kpis) {
        kpi.card.dataset.error = "true";
        kpi.value.textContent = "Error";
        kpi.detail.textContent = errorMensaje(error);
    }
    for (const [canvasId, statusId] of panelesGrafico) {
        mostrarErrorGrafico(canvasId, statusId, error);
    }
    document.getElementById("status-heatmap").textContent = `Error: ${errorMensaje(error)}`;
}

function contarErroresVisibles() {
    const erroresKpi = kpis.filter((kpi) => kpi.card.dataset.error === "true").length;
    const erroresGrafico = document.querySelectorAll(".estado-grafico:not(:empty)").length;
    return erroresKpi + erroresGrafico;
}

function renderizarDashboard(datos) {
    limpiarGraficoAnterior();
    limpiarPaneles();
    validarRespuestaBase(datos);
    prepararSelector(datos);
    renderizarKpis(datos);

    renderizarGrafico(
        "chart-modalidad-dona",
        "status-modalidad-dona",
        () => renderizarDona(datos),
    );
    renderizarGrafico(
        "chart-anual",
        "status-anual",
        () => renderizarParticipacionAnual(datos),
    );
    renderizarGrafico(
        "chart-modalidad-barras",
        "status-modalidad-barras",
        () => renderizarBarrasModalidad(datos),
    );
    renderizarGrafico(
        "chart-mensual",
        "status-tendencia",
        () => renderizarTendencia(datos),
    );
    renderizarGrafico(
        "chart-variacion",
        "status-variacion",
        () => renderizarVariaciones(datos),
    );
    try {
        renderizarHeatmap(datos);
    } catch (error) {
        document.getElementById("heatmap").replaceChildren();
        document.getElementById("heatmap-legend").replaceChildren();
        document.getElementById("status-heatmap").textContent =
            `Error: ${errorMensaje(error)}`;
    }

    const errores = contarErroresVisibles();
    if (errores > 0) {
        mostrarEstado(
            `Datos recibidos con ${errores} error(es) en tarjetas o gráficos. Revisa los mensajes señalados.`,
            "error",
        );
    } else {
        mostrarEstado("Indicadores actualizados desde la base de datos.", "exito");
    }
}

export async function actualizarDashboard() {
    botonActualizar.disabled = true;
    selectorAnio.disabled = true;
    mostrarEstado("Consultando indicadores en la base de datos...");

    try {
        const datos = await getDashboardData(selectorAnio.value);
        renderizarDashboard(datos);
        return true;
    } catch (error) {
        limpiarDashboardPorError(error);
        mostrarEstado(errorMensaje(error), "error");
        return false;
    } finally {
        botonActualizar.disabled = false;
        selectorAnio.disabled = false;
    }
}

botonActualizar.addEventListener("click", actualizarDashboard);
selectorAnio.addEventListener("change", actualizarDashboard);
actualizarDashboard();
