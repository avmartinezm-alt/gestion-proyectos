import { getDashboardData, runEtl, uploadCsv, validateCsv } from "./api.js";

const formulario = document.querySelector("#form-proceso");
const entrada = document.querySelector("#archivo-proceso");
const boton = document.querySelector("#boton-proceso");
const estado = document.querySelector("#estado-proceso");
const listaErrores = document.querySelector("#errores-proceso");
const seccionDashboard = document.querySelector(".dashboard");

// Los indicadores solo aparecen cuando el proceso termina
seccionDashboard.hidden = true;

function marcar(paso, valor) {
    document.querySelector(`#pasos li[data-paso="${paso}"]`).dataset.estado = valor;
}

function reiniciar() {
    document.querySelectorAll("#pasos li").forEach((li) => (li.dataset.estado = "pendiente"));
    listaErrores.replaceChildren();
    seccionDashboard.hidden = true;
    estado.textContent = "";
    delete estado.dataset.tipo;
}

function mostrarEstado(mensaje, tipo = "") {
    estado.textContent = mensaje;
    if (tipo) {
        estado.dataset.tipo = tipo;
    } else {
        delete estado.dataset.tipo;
    }
}

function mostrarErrores(errores) {
    listaErrores.replaceChildren();
    for (const error of errores) {
        const elemento = document.createElement("li");
        elemento.textContent = `Fila ${error.fila}: ${error.problema}`;
        listaErrores.append(elemento);
    }
}

formulario.addEventListener("submit", async (evento) => {
    evento.preventDefault();
    reiniciar();

    if (!entrada.files[0]) {
        mostrarEstado("Selecciona un archivo CSV.", "error");
        return;
    }

    boton.disabled = true;
    let pasoActual = "fuente";

    try {
        // 1. Fuente: subir el archivo
        marcar("fuente", "activo");
        mostrarEstado("Leyendo el archivo…");
        const carga = await uploadCsv(entrada.files[0]);
        marcar("fuente", "ok");

        // 2. Staging: validar el lote
        pasoActual = "staging";
        marcar("staging", "activo");
        mostrarEstado("Validando el lote…");
        const validacion = await validateCsv(carga.lote_id);
        if (!validacion.valido) {
            marcar("staging", "error");
            mostrarErrores(validacion.errores);
            mostrarEstado("El archivo tiene errores y no se integró en el datamart.", "error");
            return;
        }
        marcar("staging", "ok");

        // 3. ETL: integrar el lote validado
        pasoActual = "etl";
        marcar("etl", "activo");
        mostrarEstado(`Integrando ${validacion.filas_validas} filas en el modelo estrella…`);
        const etl = await runEtl(carga.lote_id);
        marcar("etl", "ok");

        // 4. DataMart: confirmar que la base responde y mostrar indicadores
        pasoActual = "datamart";
        marcar("datamart", "activo");
        mostrarEstado("Confirmando datos en el datamart…");
        await getDashboardData();
        marcar("datamart", "ok");

        seccionDashboard.hidden = false;
        document.dispatchEvent(new CustomEvent("datamart:actualizar"));
        mostrarEstado(
            `Proceso completo: ${etl.filas_insertadas} denuncias nuevas; ${etl.filas_reutilizadas} ya estaban integradas.`,
            "exito",
        );
    } catch (error) {
        marcar(pasoActual, "error");
        mostrarEstado(error instanceof Error ? error.message : "Ocurrió un error inesperado.", "error");
    } finally {
        boton.disabled = false;
    }
});