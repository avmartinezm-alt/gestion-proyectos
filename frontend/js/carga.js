import { runEtl, uploadCsv, validateCsv } from "./api.js";

const formulario = document.querySelector("#upload-form");
const selectorArchivo = document.querySelector("#csv-file");
const botonCarga = document.querySelector("#upload-button");
const estadoCarga = document.querySelector("#upload-status");
const botonETL = document.querySelector("#etl-button");
const listaErrores = document.querySelector("#validation-errors");
const contenedorVistaPrevia = document.querySelector("#preview-container");
const tablaVistaPrevia = document.querySelector("#preview-table");
let loteValidado = null;

function mostrarEstado(mensaje, tipo = "") {
    estadoCarga.textContent = mensaje;
    if (tipo) {
        estadoCarga.dataset.tipo = tipo;
    } else {
        delete estadoCarga.dataset.tipo;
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

function mostrarVistaPrevia(filas) {
    const encabezado = tablaVistaPrevia.querySelector("thead");
    const cuerpo = tablaVistaPrevia.querySelector("tbody");
    encabezado.replaceChildren();
    cuerpo.replaceChildren();

    const primerasFilas = filas.slice(0, 10);
    if (primerasFilas.length === 0) {
        contenedorVistaPrevia.hidden = true;
        return;
    }

    const columnas = Object.keys(primerasFilas[0]);
    const filaEncabezado = document.createElement("tr");
    for (const columna of columnas) {
        const celda = document.createElement("th");
        celda.scope = "col";
        celda.textContent = columna;
        filaEncabezado.append(celda);
    }
    encabezado.append(filaEncabezado);

    for (const fila of primerasFilas) {
        const elementoFila = document.createElement("tr");
        for (const columna of columnas) {
            const celda = document.createElement("td");
            celda.textContent = fila[columna] ?? "";
            elementoFila.append(celda);
        }
        cuerpo.append(elementoFila);
    }

    contenedorVistaPrevia.hidden = false;
}

formulario.addEventListener("submit", async (evento) => {
    evento.preventDefault();
    mostrarErrores([]);
    mostrarVistaPrevia([]);
    loteValidado = null;
    botonETL.hidden = true;

    const archivo = selectorArchivo.files[0];
    if (!archivo) {
        mostrarEstado("Selecciona un archivo CSV.", "error");
        return;
    }

    botonCarga.disabled = true;
    mostrarEstado("Cargando y validando el archivo...");
    try {
        const carga = await uploadCsv(archivo);
        const validacion = await validateCsv(carga.lote_id);
        if (!validacion.valido) {
            mostrarEstado("El archivo tiene errores y no se guardó en staging.", "error");
            mostrarErrores(validacion.errores);
            return;
        }

        mostrarEstado(
            `Archivo validado correctamente: ${validacion.filas_validas} filas listas.`,
            "exito",
        );
        mostrarVistaPrevia(validacion.vista_previa);
        loteValidado = carga.lote_id;
        botonETL.hidden = false;
    } catch (error) {
        const mensaje =
            error instanceof Error
                ? error.message
                : "No se pudo completar la carga y validación.";
        mostrarEstado(mensaje, "error");
    } finally {
        botonCarga.disabled = false;
    }
});

botonETL.addEventListener("click", async () => {
    if (!loteValidado) {
        mostrarEstado("Valida un archivo antes de iniciar la integración.", "error");
        return;
    }

    botonETL.disabled = true;
    mostrarEstado("Integrando las denuncias en el datamart...");
    try {
        const resultado = await runEtl(loteValidado);
        mostrarEstado(
            `Integración completada: ${resultado.filas_insertadas} denuncias nuevas; ` +
                `${resultado.filas_reutilizadas} ya estaban integradas.`,
            "exito",
        );
        loteValidado = null;
        botonETL.hidden = true;
        document.dispatchEvent(new CustomEvent("datamart:actualizar"));
    } catch (error) {
        const mensaje =
            error instanceof Error
                ? error.message
                : "No se pudo completar la integración ETL.";
        mostrarEstado(mensaje, "error");
    } finally {
        botonETL.disabled = false;
    }
});
