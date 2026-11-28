import { getDashboardData } from "./api.js";

const estadoDashboard = document.querySelector("#dashboard-status");
const botonActualizar = document.querySelector("#refresh-dashboard");
const valoresKPI = {
    total: document.querySelector("#kpi-total"),
    modalidad: document.querySelector("#kpi-modalidad-principal"),
    mes: document.querySelector("#kpi-mes-maximo"),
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

function validarDatos(datos) {
    if (datos.anio !== 2025) {
        throw new Error("La respuesta no corresponde al año 2025.");
    }
    if (!Number.isInteger(datos.total_denuncias) || datos.total_denuncias <= 0) {
        throw new Error("No hay un total válido para mostrar los indicadores.");
    }
    if (!Array.isArray(datos.por_mes) || datos.por_mes.length !== 12) {
        throw new Error("La respuesta debe incluir los doce meses de 2025.");
    }
    if (!Array.isArray(datos.por_modalidad) || datos.por_modalidad.length === 0) {
        throw new Error("No hay datos por modalidad para mostrar.");
    }
    if (!datos.modalidad_principal?.modalidad || !datos.mes_mas_denuncias?.nombre_mes) {
        throw new Error("Faltan los indicadores de modalidad principal o mes máximo.");
    }
    const meses = datos.por_mes.map((fila) => Number(fila.mes));
    if (new Set(meses).size !== 12 || meses.some((mes) => mes < 1 || mes > 12)) {
        throw new Error("La respuesta no contiene los doce meses sin duplicados.");
    }
    for (const fila of datos.por_mes) {
        if (!Number.isFinite(Number(fila.total)) || Number(fila.total) < 0) {
            throw new Error("La respuesta contiene una cantidad mensual inválida.");
        }
    }
    for (const fila of datos.por_modalidad) {
        if (
            !Number.isFinite(Number(fila.total)) ||
            Number(fila.total) < 0 ||
            !Number.isFinite(Number(fila.porcentaje)) ||
            Number(fila.porcentaje) < 0
        ) {
            throw new Error("La respuesta contiene datos de modalidad inválidos.");
        }
    }
    const totalMensual = datos.por_mes.reduce((total, fila) => total + Number(fila.total), 0);
    const totalModalidades = datos.por_modalidad.reduce(
        (total, fila) => total + Number(fila.total),
        0,
    );
    if (totalMensual !== datos.total_denuncias || totalModalidades !== datos.total_denuncias) {
        throw new Error("Los totales mensuales o por modalidad no coinciden con el total general.");
    }
}

function crearGrafico(id, tipo, etiquetas, valores, titulo) {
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
                },
            ],
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: { display: tipo === "doughnut" },
            },
            scales:
                tipo === "doughnut"
                    ? {}
                    : {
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

function renderizarDashboard(datos) {
    validarDatos(datos);
    if (typeof Chart === "undefined") {
        throw new Error("No se pudo cargar Chart.js para dibujar los indicadores.");
    }

    limpiarGraficos();
    valoresKPI.total.textContent = datos.total_denuncias.toLocaleString("es-PE");
    valoresKPI.modalidad.textContent =
        `${datos.modalidad_principal.modalidad} ` +
        `(${datos.modalidad_principal.porcentaje}%)`;
    valoresKPI.mes.textContent =
        `${datos.mes_mas_denuncias.nombre_mes}: ` +
        `${Number(datos.mes_mas_denuncias.total).toLocaleString("es-PE")}`;

    graficos = [
        crearGrafico(
            "chart-total",
            "bar",
            ["2025"],
            [datos.total_denuncias],
            "Total de denuncias",
        ),
        crearGrafico(
            "chart-mes",
            "line",
            datos.por_mes.map((fila) => fila.nombre_mes),
            datos.por_mes.map((fila) => fila.total),
            "Denuncias por mes",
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
    mostrarEstado("Consultando indicadores en la base de datos...");

    try {
        const datos = await getDashboardData();
        renderizarDashboard(datos);
        return true;
    } catch (error) {
        limpiarGraficos();
        const mensaje =
            error instanceof Error
                ? error.message
                : "No se pudieron consultar los indicadores.";
        mostrarEstado(mensaje, "error");
        return false;
    } finally {
        botonActualizar.disabled = false;
    }
}

botonActualizar.addEventListener("click", actualizarDashboard);
