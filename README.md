# Guía de Configuración del Entorno: Neon Cloud (PostgreSQL) + Django 

**Proyecto: Sistema de Inventario "Riza tus Rizos"** 

Se ha migrado la base de datos de PostgreSQL a la nube mediante Neon Cloud para que todo el equipo comparta un entorno centralizado sin necesidad de instalar motores de base de datos ni configurar pgAdmin en sus computadoras. Sigue estos pasos para activar tu entorno al clonar o actualizar el repositorio: 

## **1. Requisitos Previos** 

Asegúrate de tener instalado únicamente lo siguiente en tu computadora: 

- Python (versión 3.10 o superior recomendada). 

- Git para el control de versiones. 

_Nota: Ya NO es necesario instalar PostgreSQL ni pgAdmin 4 de forma local._ 

## **2. Clonar el Repositorio y Activar Entorno Virtual** 

Abre tu terminal (o la consola de VS Code) y ejecuta: 


# 1. Clonar el proyecto (si aún no lo tienes)

git clone https://github.com/N1k0-Bellic/Proyecto-Integrado.git
cd Proyecto-Integrado


# 2. Si ya tenías el repositorio clonado, descarga los últimos cambios

git pull


# 3. Crear un entorno virtual para aislar las dependencias

python -m venv .venv


# 4. Activar el entorno virtual en PowerShell o CMD:

.venv\Scripts\activate


# 5. Instalar las librerías necesarias (Django, Psycopg, python-dotenv, dj-
database-url, etc.)

pip install -r requirements.txt


## **3. Configurar las Variables de Entorno (.env)** 

El archivo settings.py ya está configurado para leer automáticamente la conexión a la nube. Por seguridad, las credenciales de Neon nunca se suben a GitHub. 

1. En la raíz del proyecto, busca el archivo llamado .env.example. 

2. Duplica ese archivo y renombra la copia para que se llame solamente .env. 

3. Abre el archivo .env y pega la siguiente URL de conexión: 

DATABASE_URL=postgresql://usuario:password@host-de-neon.aws.neon.tech/neondb?sslmode=require 

_Nota: El archivo .env está incluido en .gitignore. Puedes agregar allí variables SMTP si vas a configurar correo real, pero nunca subas esas credenciales a Git._

## **4. Verificar la Conexión y Migraciones** 

Como la base de datos está en la nube, las tablas principales ya fueron creadas. Sin embargo, ejecuta el siguiente comando para confirmar que tu entorno se conecta correctamente a Neon y <u>sincronizar cualquier migración pendiente:</u> 

python manage.py migrate

Si la conexión es exitosa, verás "No migrations to apply" o una lista de operaciones terminadas con [OK]. 

## **5. Acceso al Panel de Administración (Superusuario)** 

Al compartir todos la misma base de datos en la nube, ya existe un usuario administrador creado para /admin ( user: ****, pass: **** ). Solo ejecuta python manage.py createsuperuser si necesitas crear una cuenta personal adicional. 

## **6. Levantar el Servidor** 

Ejecuta el proyecto con: 

python manage.py runserver

Abre tu navegador y entra a http://127.0.0.1:8000/. Ya deberías ver el proyecto funcionando conectado directamente a la base de datos compartida en Neon Cloud. 

**Tip importante para el equipo:** Como ahora todos apuntamos a la misma base de datos en Neon Cloud, los registros de prueba que crees o elimines serán visibles para todo el equipo. Además, si alguien modifica los modelos en Django y hace commit, solo una persona debe ejecutar python manage.py migrate (los demás solo deberán hacer git pull). 

## Verificación de correo

Al crear una cuenta o cambiar su correo, el sistema la guarda con la verificación pendiente y envía un enlace de confirmación después de guardar los cambios. La persona podrá iniciar sesión cuando confirme el enlace. Después de iniciar sesión, siempre se abrirá el panel principal, aunque antes hubiera intentado entrar directamente a otra sección. Si el envío falla, la cuenta permanece guardada y pendiente; el administrador verá un aviso y podrá reenviar el enlace cuando el servicio de correo esté disponible.

(pendiente de implementación de verificación por enlace se necesita la consiguración de BREVO con los datos de la empresa)
### Estado del envío con Brevo

El flujo de verificación está implementado, pero el envío real mediante Brevo todavía no está configurado ni probado. En desarrollo, mientras no se active SMTP, Django muestra el mensaje y el enlace en la consola; no lo entrega al buzón.

Cuando se configure Brevo, el funcionamiento previsto será:

1. Verificar un remitente en [Brevo](https://help.brevo.com/hc/en-us/articles/208836149-Create-a-new-sender-From-name-and-From-email) y obtener las credenciales en la pestaña SMTP de [SMTP & API settings](https://app.brevo.com/settings/keys/smtp). Se usa la clave SMTP, no la clave API.
2. Guardar las credenciales y el remitente verificado en el ".env" local, sin subirlos a Git.
3. Activar el backend SMTP de Django con "EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend" y reiniciar el servidor. La configuración preparada usa "smtp-relay.brevo.com", puerto "587" y TLS.
4. Al crear una cuenta o cambiar su correo, el sistema enviaría un enlace al buzón. La persona tendría que confirmarlo para iniciar sesión. Si el envío falla, la cuenta seguiría pendiente y el administrador podría reenviar el enlace.

El enlace de verificación expira 15 minutos después de generarse.

