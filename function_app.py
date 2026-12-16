from __future__ import annotations

import azure.functions as func

from blueprints.alertas_bp import bp as alertas_bp
from blueprints.clientes_bp import bp as clientes_bp
from blueprints.filas_bp import bp as filas_bp
from blueprints.ingestao_bp import bp as ingestao_bp

app = func.FunctionApp(http_auth_level=func.AuthLevel.ANONYMOUS)

app.register_blueprint(filas_bp)
app.register_blueprint(clientes_bp)
app.register_blueprint(alertas_bp)
app.register_blueprint(ingestao_bp)
