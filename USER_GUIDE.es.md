# Cómo traducir y subir tu trabajo

[English](USER_GUIDE.md)

## Iniciar el servidor

Abrí una terminal en la carpeta del proyecto y ejecutá:

```bash
.venv/bin/python run.py
```

Este setup admite Linux y Python 3.12 o posterior. Windows y macOS no están validados. Si es la primera vez, prepará el entorno e iniciá el servidor con:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install --require-hashes -r requirements.txt
.venv/bin/python run.py
```

Dejá esa terminal abierta y abrí **http://127.0.0.1:8765** en el navegador. Para detener el servidor, pulsá **Ctrl+C** en la terminal.

## Preparar el glosario de tu idioma

El glosario registra la terminología acordada para tu idioma: cargos WCA, nombres de eventos, formatos, equipamiento y otros términos recurrentes. La aplicación lo usa para orientar las propuestas y señalar terminología para revisar. El significado, la gramática y el contexto siguen requiriendo revisión humana.

Después de conectar Weblate y seleccionar el idioma de destino, revisá el glosario **antes de pulsar Sincronizar y traducir**:

1. Abrí **Configurar glosario**. La ventana muestra el catálogo predeterminado o personal del idioma seleccionado. Actualmente se incluyen predeterminados revisados para **es-419**, **fr** y **fr-CA**. Los demás idiomas pueden empezar con un catálogo pequeño; no es necesario tener un glosario completo para usar la herramienta. Los términos adicionales descargados de Weblate se guardan en la copia de la sesión, en vez de mostrarse en esta ventana.
2. Buscá los términos importantes y compará sus traducciones de referencia con las que ya utiliza tu equipo. Empezá con unos 15–25 términos sobre cargos WCA, nombres de eventos, formatos y equipamiento. Algunos ejemplos son Trainee Delegate, competition, event, attempt, solve, puzzle, scramble, time limit, cutoff, average, mean y scorecard. Cada idioma necesita sus propias traducciones revisadas.
3. Usá **Agregar término** para las entradas que falten. Escribí el término en inglés, su traducción preferida y una nota de uso si ayuda a aclarar el contexto. Poné una variante por línea. Marcá una traducción como prohibida solo cuando el equipo haya acordado evitarla expresamente; una alternativa no es incorrecta automáticamente. Pulsá **Guardar término** en cada entrada.
4. Guardá el glosario antes de crear una sesión con **Sincronizar y traducir**. Si lo modificás después de crearla, volvé a sincronizar para usar la versión actualizada. Retomar una sesión existente conserva el glosario original de esa sesión.

Si varias personas traducen tu idioma, acuerden una referencia compartida con el equipo. Podés cargar términos a mano o revisar un candidato preparado desde el corpus inglés/traducido existente usando el [prompt del README](README.es.md#glosarios-por-idioma). Un candidato generado con IA necesita la revisión de alguien que domine el idioma antes de adoptarlo.

Los cambios de la UI son personales y se guardan en tu carpeta local de datos. Para aportar el glosario revisado del equipo, pulsá **Exportar glosario** y compartí el archivo con quien mantiene la herramienta para incluirlo como predeterminado del repositorio. Otro traductor puede cargar un archivo acordado con **Importar glosario**, que reemplaza todo su catálogo configurado de ese idioma; exportá una copia de respaldo primero. Compartir los cambios del glosario local con Weblate es un proceso manual separado.

Los catálogos personales tienen prioridad sobre los predeterminados del repositorio. Revisá las actualizaciones con el equipo al adoptar una versión compartida más reciente. El [README](README.es.md#glosarios-por-idioma) documenta el formato, la validación y la importación directa.

## Traducir desde otro idioma (por ejemplo fr → fr-CA)

Si tu idioma se adapta de otro en lugar del inglés, elegilo en **Más opciones → Idioma de referencia** antes de sincronizar. La elección se recuerda por idioma de destino y la opción predeterminada **Ninguno** mantiene el flujo habitual desde el inglés (fr-CA empieza con el francés seleccionado). Primero subí a Weblate las traducciones del idioma de referencia: la sincronización las descarga en modo de solo lectura. Cada entrada muestra el texto de referencia con resaltadas las palabras que tu glosario pide cambiar (por ejemplo *Petit-déjeuner → Déjeuner*). **Usar … como propuestas** copia la referencia en las propuestas para que solo edites lo que cambia; la diferencia se muestra contra la referencia. Las propuestas de IA y del chat también reciben la referencia; si una no te convence, **Usar …** (atajo U) pone la referencia en el editor. Nada se aprueba automáticamente.

## En la aplicación

1. Elegí **🇺🇸 EN** para inglés o **🇦🇷 ES** para español. Esto cambia solo la interfaz.
2. Abrí **Conexiones**.
3. Iniciá sesión en [Weblate de WCA](https://translate.worldcubeassociation.org/), pulsá tu icono de usuario arriba a la derecha y entrá en **Settings → API access** (en versiones nuevas, **Developer settings**). Copiá tu token de API. Volvé a la aplicación, pegalo en **Token de Weblate** y pulsá **Guardar**.
4. Pulsá **Conectar ChatGPT** y completá el inicio de sesión. Volvé a la aplicación y cerrá **Conexiones** con **×**.
   ¿Usás Claude? Instalá [Claude Code](https://code.claude.com/docs), ejecutá `claude auth login` en una terminal con tu suscripción de Claude y elegí **Claude Code · local** en **IA** dentro de la aplicación. No hace falta el botón de ChatGPT. Si tenés `ANTHROPIC_API_KEY` definida en tu computadora, el uso se factura a esa API key en lugar de tu suscripción.
   ¿Querés una opción gratuita? Ejecutá `pipx install libretranslate` una vez y después elegí **Argos · LibreTranslate** en **IA**. La aplicación inicia LibreTranslate sola y lo detiene cuando la cerrás. El primer uso de cada idioma descarga su modelo (de 150 a 400 MB); los usos siguientes funcionan sin conexión. Solo si administrás tu propio servidor LibreTranslate (por ejemplo con Docker), pegá su dirección (como `http://127.0.0.1:5000`) en **Conexiones**, en **Argos · LibreTranslate**, y pulsá **Guardar**; una dirección guardada se usa en lugar de la instalación local hasta que reiniciés la aplicación (definí `LIBRETRANSLATE_URL` en `.env` para conservarla). No tiene glosario ni conocimiento del contexto y rinde peor en etiquetas cortas de la interfaz. No hay modelo de inglés para croata, kazajo, mongol, galés, islandés ni serbio. Las variantes regionales como `es_419` y `fr_CA` usan el modelo genérico, y cada propuesta traducida lo indica. Si el motor rompe los marcadores de una entrada, esa entrada conserva el texto en inglés con una nota.
5. Elegí el **Componente** en el que querés trabajar: **Locales**, **Payload CMS** o **Regulations**.
6. En **Idioma de destino**, elegí el idioma al que querés traducir. Esperá que termine de cargar. Antes de generar, [revisá el glosario de tu idioma](#preparar-el-glosario-de-tu-idioma).
7. Pulsá **Sincronizar y traducir**. Si aparece **Continuar traducción**, pulsalo hasta que las propuestas estén listas. Si no hay pendientes, terminaste con ese componente.
8. Leé el original en inglés y cada propuesta. Pulsá **Aceptar** si está bien. Para cambiarla, pulsá **Editar**, corregí el texto y pulsá **Aprobar mi edición**. Conservá las variables como `%{name}` y `%s`. Revisá cada forma plural que aparezca. **Rechazar** conserva la traducción original; **Dejar pendiente** saltea esa entrada por ahora.
9. Pulsá **Descargar traducción**. Si aparece un control que necesita atención, pulsá **Corregir aquí**, corregí el texto y pulsá **Guardar corrección**. Si aparece un conflicto en la revisión, elegí qué versión conservar antes de volver a intentar. Confirmá las advertencias restantes y que se omitirán las entradas pendientes.
10. Pulsá **Descargar archivo**. Fijate dónde lo guarda el navegador. El nombre identifica idioma y componente: `<idioma>_<componente>_reviewed.yaml`, `.json` o `.po`.

El recordatorio de finalización aparece al terminar o reabrir explícitamente una revisión. Se oculta al cambiar de componente o idioma, iniciar otra sincronización o cerrarlo. Después de subir el archivo en Weblate, pulsá **Ya lo subí** para cerrar el recordatorio; esto no cambia tus decisiones de revisión. Volvé a sincronizar para consultar el estado remoto actual. Una revisión terminada que se restaura al abrir la aplicación no muestra el recordatorio automáticamente.

## En Weblate

11. Iniciá sesión en [Weblate de WCA](https://translate.worldcubeassociation.org/). Abrí el **proyecto WCA** y después el **mismo componente e idioma** que elegiste en la aplicación.
12. Pulsá **Files → Upload translation** (a veces **Upload**) y elegí el archivo que acabás de descargar.
13. Elegí **Add as translation**. Para Locales, podés elegir **Add as suggestion** si querés que alguien lo revise allí y la opción está disponible. **No elijas Replace existing translation file.** Si Weblate pregunta si querés sobrescribir traducciones existentes, revisá los cambios remotos antes de hacerlo.
14. Confirmá la carga. Leé el resultado y comprobá que tus textos aparezcan correctamente. Si no aparece la opción para subir archivos, pedile permisos a quien administra el proyecto.

**Nunca subas archivos cuyo nombre empiece con `DEMO_` o `SIMULATION_`: son archivos de prueba.**

## Corregir controles de Weblate

Weblate ejecuta controles de calidad sobre cada traducción: espacios, puntuación final, etiquetas, plurales, texto idéntico al inglés y otros. Un idioma puede estar traducido por completo y aun así mostrar cadenas con controles fallidos. Este flujo revisa solo esas cadenas, en cualquier idioma.

1. Elegí el **Componente** y el **Idioma de destino**, y hacé clic en **Corregir controles de Weblate**. Cuando Weblate lo informa, el botón muestra cuántas cadenas no pasan un control. La aplicación lee los controles fallidos de Weblate sin cambiar nada ahí; puede tardar un minuto.
2. Elegí cómo obtener las propuestas. **Revisar con correcciones automáticas (N)** no necesita IA: la mayoría de las cadenas que solo fallan controles de espacios, saltos de línea o puntuación final reciben una corrección lista, y las demás cadenas conservan su traducción para que las edites. **Corregir el resto con IA** además le pide a la conexión de IA elegida un cambio pequeño en las cadenas sin corrección automática. Argos no puede hacerlo, porque solo traduce desde el inglés.
3. Cada entrada nombra sus controles fallidos y enlaza a la cadena en Weblate. Revisala como cualquier propuesta: **Aceptar**, **Editar** o **Rechazar**.
4. Para ir más rápido, elegí un control en **Mostrar**. **Aceptar todas las correcciones automáticas (N)** acepta entonces, con una sola confirmación, la corrección automática pendiente de cada cadena que solo falla ese control y no tiene otro motivo de revisión, como un texto en inglés que cambió o una marca de «necesita revisión». Después podés cambiar cada una.
5. Cuando un control es una falsa alarma (un nombre que se escribe igual en ambos idiomas, una sigla en mayúsculas), hacé clic en **No es un problema**, o presioná la tecla **N**. La entrada figura como rechazada, y su traducción queda como está. Aceptar o aprobar un texto igual a la traducción existente marca la cadena como «no es un problema» de la misma manera. La cadena no vuelve a aparecer por ese control salvo que cambie su traducción, o que más tarde cambies el texto de esa entrada o la dejes otra vez pendiente, lo que retira la marca.
6. Hacé clic en **Descargar traducción** y subí el archivo descargado como se describe en **En Weblate**.
7. La aplicación solo lee de Weblate, así que no puede descartar un control ahí. **Para descartar en Weblate** lista las cadenas que marcaste como «no es un problema» en todos los componentes del idioma, agrupadas por control y cada una con un enlace directo: abrilo y descartá el control en Weblate. **Descargar esta lista** guarda la lista en un archivo. Más tarde, hacé clic otra vez en **Corregir controles de Weblate** para ver qué queda.

Una corrección automática se ofrece solo cuando la aplicación está segura del texto correcto para tu idioma. En francés, un espacio faltante antes de `;`, `!` o `?` se convierte en un espacio fino de no separación, y un espacio faltante antes de `:` en un espacio de no separación. Nada se aprueba sin tu clic.

## Revisar consistencia

Con el tiempo, un mismo texto o término en inglés puede terminar traducido de varias maneras. **Revisar consistencia** encuentra esos casos en la traducción que descargó la sesión abierta y te deja elegir una sola traducción. Los textos repetidos se encuentran en cualquier idioma. Los términos se buscan como palabras completas, así que en un idioma que se escribe sin espacios entre palabras, como el japonés, el chino o el tailandés, se encuentran pocos términos.

1. Primero sincronizá el componente y el idioma, para que haya una sesión abierta. Después hacé clic en **Revisar consistencia**.
2. La ventana lista tres tipos de grupos. **Mismo texto en inglés** reúne cadenas idénticas en inglés con traducciones distintas. **Término del glosario** reúne un término cuyas cadenas usan una traducción que tu glosario prohíbe. **Término encontrado por el agente** se explica al final de esta sección. Debajo de cada traducción, **Cadenas** lista las cadenas que la usan (las primeras 100 cuando hay más), para que puedas juzgar cada caso: cada una muestra su clave de contexto, el texto en inglés, la traducción y el comentario de desarrollo cuando lo hay, y **Cadenas a su lado en el archivo** muestra las dos cadenas anteriores y las dos siguientes. Los grupos del tipo **Mismo texto en inglés** cuyas traducciones difieren solo en una terminación gramatical (singular y plural, masculino y femenino) suelen depender de su contexto: se listan solo después de hacer clic en **Mostrarlos** al final de la lista.
3. Marcá un grupo para corregirlo y elegí la **Traducción que se conserva**. Un término del glosario empieza con la traducción que tu glosario prefiere, cuando tiene una, y para cualquier término podés escribir otra. Cada traducción de un grupo marcado muestra entonces su estado: **Se conserva** en verde, **Se reemplaza** en rojo, **Queda como está** en gris. Desmarcá una traducción que está bien donde se usa, para dejarla como está: el inglés "New" puede ser un botón («Crear») en un lugar y un adjetivo en otro. Para una traducción reemplazada de un término, el campo **Reemplazar «…» por** fija la redacción exacta cuando la traducción que se conserva no encaja tal cual: donde se conserva «monde», «mondial» puede tener que pasar a «du monde». La línea debajo de ese campo muestra en qué se convierte la primera cadena que usa la traducción reemplazada. Cada cadena de una traducción reemplazada tiene su propia marca: desmarcá una cadena para dejar afuera esa sola cadena. La traducción que tu glosario prefiere siempre figura como conservada. **Otra redacción** representa las cadenas que no usan ninguna de las traducciones listadas; marcala para revisar esas cadenas a mano.
4. Hacé clic en **Revisar los grupos elegidos**. La aplicación descarga la traducción otra vez y prepara una sesión de revisión que contiene solo las cadenas que usan una traducción que elegiste reemplazar. Hacé clic en **Revisar con correcciones automáticas (N)**. Cuando el reemplazo es posible, una cadena de un texto repetido recibe como propuesta la traducción que se conserva, y una cadena con un término reemplazado recibe su propio texto con ese término reemplazado. Cualquier otra cadena, como las de **Otra redacción**, conserva su texto para que la edites.
5. Revisá las propuestas como siempre. En **Mostrar**, las propuestas de un texto repetido se pueden aceptar juntas. Un término reemplazado se acepta cadena por cadena, porque las palabras que lo rodean pueden tener que concordar con el término nuevo.
6. Si una cadena está bien como está, hacé clic en **No es un problema**. La misma elección no vuelve a poner esa cadena en la cola.
7. Hacé clic en **Descargar traducción** y subí el archivo descargado como se describe en **En Weblate**.

Para encontrar términos que no están en tu glosario, abrí **Encontrar más términos con tu agente de chat** en la ventana, pegá el prompt en el chat de este proyecto y, cuando el agente termine, hacé clic en **Revisar de nuevo**. La aplicación conserva solo las observaciones del agente que puede confirmar en el texto. Cuando hacés clic en **Revisar los grupos elegidos** con un término así marcado, el término se agrega a tu glosario con la traducción que se conserva como preferida y las reemplazadas como prohibidas (salvo una traducción reemplazada que forma parte de la que se conserva), para que las propuestas de las sesiones siguientes sigan tu elección.
