import logging

from cloudinary.exceptions import Error as CloudinaryError
from cloudinary.uploader import upload
from django.conf import settings
from django.http import JsonResponse
from django.views.decorators.http import require_POST

logger = logging.getLogger(__name__)

ALLOWED_CONTENT_TYPES = {
    "image/jpeg",
    "image/png",
    "image/webp",
    "image/gif",
}


@require_POST
def tinymce_upload(request):
    """
    Upload de imagens do TinyMCE para o Cloudinary.

    - Somente usuários staff
    - Protegido por CSRF (o editor envia o header X-CSRFToken)
    - Aceita apenas imagens até MAX_UPLOAD_SIZE
    - Retorna {"location": url}, formato esperado pelo TinyMCE
    """
    if not request.user.is_authenticated or not request.user.is_staff:
        return JsonResponse({"error": "Não autorizado"}, status=403)

    image = request.FILES.get("file")

    if image is None:
        return JsonResponse({"error": "Nenhum arquivo enviado"}, status=400)

    if image.content_type not in ALLOWED_CONTENT_TYPES:
        return JsonResponse(
            {"error": "Formato não permitido. Use JPG, PNG, WEBP ou GIF."},
            status=400,
        )

    if image.size > settings.MAX_UPLOAD_SIZE:
        return JsonResponse(
            {"error": "Arquivo maior que o limite permitido."},
            status=400,
        )

    try:
        result = upload(
            image,
            folder="posts",
            resource_type="image",
            use_filename=True,
            unique_filename=True,
        )
    except CloudinaryError:
        logger.exception("Falha no upload de imagem para o Cloudinary")
        return JsonResponse(
            {"error": "Falha ao enviar a imagem. Tente novamente."},
            status=502,
        )

    return JsonResponse({"location": result["secure_url"]})
