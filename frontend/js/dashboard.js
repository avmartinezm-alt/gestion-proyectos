import { getDashboardData } from "./api.js";

const estadoDashboard = document.querySelector("#dashboard-status");
const botonActualizar = document.querySelector("#refresh-dashboard");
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
    const listas = ["por_sector", "por_tipo_delito", "por_mes", "por_hora"];
    if (!Number.isInteger(datos.total_denuncias) || datos.total_denuncias <= 0) {
        throw new Error("La respuesta no incluye un total de denuncias válido.");
    }

    for (const nombre of listas) {
        if (!Array.isArray(datos[nombre]) || datos[nombre].length === 0) {
            throw new Error(`La respuesta no incluye datos para ${nombre}.`);
        }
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
                legend: { display: false },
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

async function actualizarDashboard() {
    for (const grafico of graficos) {
        grafico.destroy();
    }
    graficos = [];
    botonActualizar.disabled = true;
    mostrarEstado("Consultando indicadores en la base de datos...");

    try {
        if (typeof Chart === "undefined") {
            throw new Error("No se pudo cargar Chart.js para dibujar los indicadores.");
        }

        const datos = await getDashboardData();
        validarDatos(datos);

        graficos = [
            crearGrafico(
                "chart-total",
                "bar",
                ["Total"],
                [datos.total_denuncias],
                "Denuncias",
            ),
            crearGrafico(
                "chart-sector",
                "bar",
                datos.por_sector.map((fila) => fila.sector),
                datos.por_sector.map((fila) => fila.total),
                "Denuncias por sector",
            ),
            crearGrafico(
                "chart-tipo",
                "bar",
                datos.por_tipo_delito.map((fila) => fila.tipo_delito),
                datos.por_tipo_delito.map((fila) => fila.total),
                "Denuncias por tipo de delito",
            ),
            crearGrafico(
                "chart-mes",
                "line",
                datos.por_mes.map((fila) => fila.mes),
                datos.por_mes.map((fila) => fila.total),
                "Denuncias por mes",
            ),
            crearGrafico(
                "chart-hora",
                "line",
                datos.por_hora.map((fila) => String(fila.hora)),
                datos.por_hora.map((fila) => fila.total),
                "Denuncias por hora",
            ),
        ];
        mostrarEstado("Indicadores actualizados desde la base de datos.", "exito");
    } catch (error) {
        const mensaje =
            error instanceof Error
                ? error.message
                : "No se pudieron consultar los indicadores.";
        mostrarEstado(mensaje, "error");
    } finally {
        botonActualizar.disabled = false;
    }
}

botonActualizar.addEventListener("click", actualizarDashboard);
document.addEventListener("datamart:actualizar", actualizarDashboard);
actualizarDashboard();
