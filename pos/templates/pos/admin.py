<!DOCTYPE html>
<html>
<head>
    <title>ATR Point - Sistema de Ventas</title>
    <style>
        body { font-family: Arial; background: #f0f2f5; margin: 0; padding: 20px; }
        .container { max-width: 1200px; margin: auto; background: white; padding: 20px; border-radius: 10px; }
        .menu { background: #2c3e50; padding: 15px; margin-bottom: 20px; border-radius: 10px; text-align: center; }
        .menu a { color: white; margin: 0 10px; text-decoration: none; display: inline-block; padding: 5px 10px; }
        .menu a:hover { background: #3498db; border-radius: 5px; }
        h1 { color: #2c3e50; text-align: center; }
        footer { text-align: center; margin-top: 20px; padding: 10px; color: #666; font-size: 0.8em; border-top: 1px solid #ddd; }
    </style>
</head>
<body>
    <div class="container">
        <div class="menu">
            <a href="/">🏠 Inicio</a>
            <a href="/venta/">🛒 Venta</a>
            <a href="/dashboard/">📊 Dashboard</a>
            <a href="/productos/">📦 Productos</a>
            <a href="/clientes/">👥 Clientes</a>
            <a href="/cotizaciones/">📋 Cotizaciones</a>
            <a href="/ncf/">📄 NCF</a>
            <a href="/reportes/">📈 Reportes</a>
            <a href="/gastos/">💰 Gastos</a>
            <a href="/usuarios/">👤 Usuarios</a>
        </div>
        
        {% block content %}
        {% endblock %}
        
        <footer>
            ATR Point - Sistema de Ventas Profesional
        </footer>
    </div>
</body>
</html>