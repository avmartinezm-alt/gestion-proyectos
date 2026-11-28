import { getDashboardData } from "./api.js";

const estadoDashboard = document.querySelector("#dashboard-status");
const botonActualizar = document.querySelector("#refresh-dashboard");
const selectorAnio = document.querySelector("#year-filter");
const rangoAnios = document.querySelector("#range-years");
const valoresKPI = {
    total: document.querySelector("#kpi-total"),
    totalContexto: document.querySelector("#kpi-total-contexto"),
    modalidad: document.querySelector("#kpi-modalidad-principal"),
    modalidadGeneral: document.querySelector("#kpi-modalidad-general"),
    mes: document.querySelector("#kpi-mes-maximo"),
    mesGeneral: document.querySelector("#kpi-mes-general"),
    anioMaximo: document.querySelector("#kpi-anio-maximo"),
};
let graficos = [];

function mostrarEstado(mensaje, tipo = "") {
    estadoDashboard.textContent = mensaje;
    if (tipo) {
        estadoDashboard.dataset.tipo = tipo;
    } else {
        delete estadoDashboard.dataset.tipo;
    }
}

function validarListaModalidad(filas, totalEsperado) {
    if (!Array.isArray(filas) || filas.length === 0) {
        throw new Error("No hay datos por modalidad para mostrar.");
    }
    for (const fila of filas) {
        if (
            !fila.modalidad ||
            !Number.isInteger(Number(fila.total)) ||
            Number(fila.total) < 0 ||
            !Number.isFinite(Number(fila.porcentaje)) ||
            Number(fila.porcentaje) < 0
        ) {
            throw new Error("La respuesta contiene datos de modalidad inválidos.");
        }
    }
    if (filas.reduce((total, fila) => total + Number(fila.total), 0) !== totalEsperado) {
        throw new Error("Los totales por modalidad no coinciden con el total consultado.");
    }
}

function validarDatos(datos) {
    if (!Array.isArray(datos.anios_disponibles) || datos.anios_disponibles.length === 0) {
        throw new Error("La respuesta no contiene años cargados.");
    }
    if (
        !datos.rango_anios ||
        datos.rango_anios.desde !== Math.min(...datos.anios_disponibles) ||
        datos.rango_anios.hasta !== Math.max(...datos.anios_disponibles)
    ) {
        throw new Error("El rango de años cargados no es válido.");
    }
    if (
        !Number.isInteger(datos.total_denuncias) ||
        datos.total_denuncias <= 0 ||
        !Number.isInteger(datos.total_general) ||
        datos.total_general <= 0
    ) {
        throw new Error("No hay un total válido para mostrar los indicadores.");
    }
    if (!Array.isArray(datos.total_por_anio) || datos.total_por_anio.length === 0) {
        throw new Error("La respuesta no contiene totales por año.");
    }
    const totalAnual = datos.total_por_anio.reduce((total, fila) => {
        if (!Number.isInteger(Number(fila.anio)) || !Number.isInteger(Number(fila.total))) {
            throw new Error("La respuesta contiene un total anual inválido.");
        }
        return total + Number(fila.total);
    }, 0);
    if (totalAnual !== datos.total_general) {
        throw new Error("Los totales por año no coinciden con el total general.");
    }
    const anioSolicitado = selectorAnio.value ? Number(selectorAnio.value) : null;
    if (!Array.isArray(datos.por_mes) || datos.por_mes.length === 0) {
        throw new Error("No hay datos mensuales para mostrar la tendencia.");
    }
    const clavesMensuales = new Set();
    for (const fila of datos.por_mes) {
        const clave = `${fila.anio}-${fila.mes}`;
        if (
            !Number.isInteger(Number(fila.anio)) ||
            !Number.isInteger(Number(fila.mes)) ||
            Number(fila.mes) < 1 ||
            Number(fila.mes) > 12 ||
            typeof fila.nombre_mes !== "string" ||
            !fila.nombre_mes ||
            !Number.isFinite(Number(fila.total)) ||
            Number(fila.total) < 0 ||
            clavesMensuales.has(clave)
        ) {
            throw new Error("La respuesta contiene datos mensuales inválidos.");
        }
        clavesMensuales.add(clave);
    }
    if (
        datos.por_mes.reduce((total, fila) => total + Number(fila.total), 0) !==
        datos.total_general
    ) {
        throw new Error("Los totales mensuales no coinciden con el total general.");
    }
    if (
        datos.por_mes
            .filter((fila) => anioSolicitado === null || fila.anio === anioSolicitado)
            .reduce((total, fila) => total + Number(fila.total), 0) !==
        datos.total_denuncias
    ) {
        throw new Error("El total mensual no coincide con el año seleccionado.");
    }
    validarListaModalidad(datos.por_modalidad, datos.total_denuncias);
    validarListaModalidad(datos.por_modalidad_general, datos.total_general);

    if (datos.anio_seleccionado !== anioSolicitado) {
        throw new Error("La respuesta no corresponde al año seleccionado.");
    }
    if (
        !datos.modalidad_principal?.modalidad ||
        !datos.modalidad_principal_general?.modalidad ||
        !datos.mes_mas_denuncias?.nombre_mes ||
        !datos.mes_mas_denuncias_general?.nombre_mes ||
        !datos.anio_mas_denuncias?.anio
    ) {
        throw new Error("Faltan los indicadores principales de la respuesta.");
    }
}

function crearGrafico(
    id,
    tipo,
    etiquetas,
    valores,
    titulo,
    opcionesDataset = {},
) {
    const lienzo = document.querySelector(`#${id}`);
    return new Chart(lienzo, {
        type: tipo,
        data: {
            labels: etiquetas,
            datasets: [
                {
                    label: titulo,
                    data: valores,
                    backgroundColor: [
                        "#187d80",
                        "#e7a83e",
                        "#4169a1",
                        "#9b5b8f",
                        "#65a66a",
                        "#d66c4e",
                        "#6c7d91",
                    ],
                    borderColor: "#176b73",
                    borderWidth: 2,
                    tension: 0.25,
                    ...opcionesDataset,
                },
            ],
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: { display: tipo === "doughnut" },
            },
            scales: {
                y: {
                    beginAtZero: true,
                    ticks: { precision: 0 },
                },
            },
        },
    });
}

function limpiarGraficos() {
    for (const grafico of graficos) {
        grafico.destroy();
    }
    graficos = [];
}

function limpiarIndicadores() {
    for (const elemento of Object.values(valoresKPI)) {
        elemento.textContent = "—";
    }
    rangoAnios.textContent = "";
}

function textoMes(fila) {
    return `${fila.nombre_mes} ${fila.anio}: ${Number(fila.total).toLocaleString("es-PE")}`;
}

function renderizarDashboard(datos) {
    validarDatos(datos);
    if (typeof Chart === "undefined") {
        throw new Error("No se pudo cargar Chart.js para dibujar los indicadores.");
    }

    selectorAnio.replaceChildren(new Option("Todos los años", ""));
    for (const anio of datos.anios_disponibles) {
        selectorAnio.append(new Option(String(anio), String(anio)));
    }
    selectorAnio.value =
        datos.anio_seleccionado === null ? "" : String(datos.anio_seleccionado);

    limpiarGraficos();
    const anio = datos.anio_seleccionado;
    valoresKPI.total.textContent = datos.total_denuncias.toLocaleString("es-PE");
    valoresKPI.totalContexto.textContent =
        anio === null
            ? "Todos los años"
            : `Año ${anio} · General: ${datos.total_general.toLocaleString("es-PE")}`;

    valoresKPI.modalidad.textContent =
        `${datos.modalidad_principal.modalidad} ` +
        `(${datos.modalidad_principal.porcentaje}%)`;
    valoresKPI.modalidadGeneral.textContent =
        anio === null
            ? "Resultado general"
            : `General: ${datos.modalidad_principal_general.modalidad} ` +
              `(${datos.modalidad_principal_general.porcentaje}%)`;

    valoresKPI.mes.textContent = textoMes(datos.mes_mas_denuncias);
    valoresKPI.mesGeneral.textContent =
        anio === null
            ? "Resultado general"
            : `General: ${textoMes(datos.mes_mas_denuncias_general)}`;
    valoresKPI.anioMaximo.textContent =
        `${datos.anio_mas_denuncias.anio}: ` +
        `${Number(datos.anio_mas_denuncias.total).toLocaleString("es-PE")}`;
    rangoAnios.textContent =
        `Años cargados: ${datos.rango_anios.desde} - ${datos.rango_anios.hasta}`;

    const tendencia = datos.por_mes;
    const colorSeleccionado = "#e7a83e";
    const colorNormal = "#187d80";
    graficos = [
        crearGrafico(
            "chart-total",
            "bar",
            datos.total_por_anio.map((fila) => String(fila.anio)),
            datos.total_por_anio.map((fila) => fila.total),
            "Denuncias",
            {
                backgroundColor: datos.total_por_anio.map((fila) =>
                    fila.anio === anio ? colorSeleccionado : colorNormal,
                ),
            },
        ),
        crearGrafico(
            "chart-mes",
            "line",
            tendencia.map((fila) => `${fila.nombre_mes} ${fila.anio}`),
            tendencia.map((fila) => fila.total),
            "Denuncias mensuales",
            {
                pointBackgroundColor: tendencia.map((fila) =>
                    fila.anio === anio ? colorSeleccionado : colorNormal,
                ),
                pointBorderColor: tendencia.map((fila) =>
                    fila.anio === anio ? colorSeleccionado : colorNormal,
                ),
                pointRadius: tendencia.map((fila) => (fila.anio === anio ? 6 : 3)),
                pointHoverRadius: 7,
            },
        ),
        crearGrafico(
            "chart-modalidad",
            "bar",
            datos.por_modalidad.map(
                (fila) => `${fila.modalidad} (${fila.porcentaje}%)`,
            ),
            datos.por_modalidad.map((fila) => fila.total),
            "Denuncias por modalidad",
        ),
    ];
    mostrarEstado("Indicadores actualizados desde la base de datos.", "exito");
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
        limpiarGraficos();
        limpiarIndicadores();
        const mensaje =
            error instanceof Error
                ? error.message
                : "No se pudieron consultar los indicadores.";
        mostrarEstado(mensaje, "error");
        return false;
    } finally {
        botonActualizar.disabled = false;
        selectorAnio.disabled = false;
    }
}

botonActualizar.addEventListener("click", actualizarDashboard);
selectorAnio.addEventListener("change", actualizarDashboard);
