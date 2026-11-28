async function leerRespuesta(response) {
    let datos;
    try {
        datos = await response.json();
    } catch (error) {
        throw new Error("El servidor devolvió una respuesta no válida.", {
            cause: error,
        });
    }

    if (!response.ok) {
        const detalle =
            typeof datos.detail === "string"
                ? datos.detail
                : `La solicitud falló (HTTP ${response.status}).`;
        throw new Error(detalle);
    }

    return datos;
}

export async function uploadCsv(file) {
    if (!file) {
        throw new Error("Selecciona un archivo CSV.");
    }

    const formulario = new FormData();
    formulario.append("file", file);

    const response = await fetch("/upload", {
        method: "POST",
        body: formulario,
    });

    return leerRespuesta(response);
}

export async function validateCsv(loteId) {
    const response = await fetch("/validate", {
        method: "POST",
        headers: {
            "Content-Type": "application/json",
        },
        body: JSON.stringify({ lote_id: loteId }),
    });

    return leerRespuesta(response);
}

export async function runEtl(loteId) {
    const response = await fetch("/etl", {
        method: "POST",
        headers: {
            "Content-Type": "application/json",
        },
        body: JSON.stringify({ lote_id: loteId }),
    });

    return leerRespuesta(response);
}

export async function getDashboardData(anio = "") {
    const consulta = anio ? `?anio=${encodeURIComponent(anio)}` : "";
    const response = await fetch(`/dashboard${consulta}`);
    return leerRespuesta(response);
}
