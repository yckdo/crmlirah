# ============================================================
# GED LIRAH — Admin Folders Router
# ============================================================
# Endpoints :
# - GET    /api/v1/admin/folders
# - GET    /api/v1/admin/folders/tree
# - POST   /api/v1/admin/folders
# - PATCH  /api/v1/admin/folders/{folder_id}
# - DELETE /api/v1/admin/folders/{folder_id}
#
# Objectif :
# - gérer une arborescence de dossiers
# - rattacher des documents à des dossiers
# - renvoyer soit une liste plate, soit un arbre complet
#
# CORRECTION :
# - l'arborescence /tree ne doit renvoyer que les documents actifs
# - sinon les documents soft-delete réapparaissent dans le front
# ============================================================

from typing import Optional, List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from ...core.database import get_db
from ...models.folder import Folder
from ...models.document import Document
from ...models.admin_user import AdminUser
from .auth import get_current_admin


# ============================================================
# Router
# ============================================================
router = APIRouter(prefix="/admin/folders", tags=["Folders"])


# ============================================================
# Schemas — Input
# ============================================================

class FolderCreate(BaseModel):
    """
    Payload de création d'un dossier.
    - name : nom du dossier
    - parent_id : dossier parent optionnel
    """
    name: str = Field(..., min_length=1, max_length=255)
    parent_id: Optional[UUID] = None


class FolderUpdate(BaseModel):
    """
    Payload de mise à jour d'un dossier.
    - name : nouveau nom optionnel
    - parent_id : nouveau parent optionnel
    """
    name: Optional[str] = Field(default=None, min_length=1, max_length=255)
    parent_id: Optional[UUID] = None


# ============================================================
# Schemas — Output
# ============================================================

class FolderResponse(BaseModel):
    """
    Réponse standard d'un dossier en liste plate.
    """
    id: UUID
    name: str
    parent_id: Optional[UUID]
    created_at: str
    documents_count: int


class FolderTreeDocument(BaseModel):
    """
    Document retourné à l'intérieur d'un noeud de l'arbre.
    """
    id: UUID
    original_filename: str
    mime_type: Optional[str] = None
    size: Optional[int] = None
    uploaded_at: Optional[str] = None
    is_active: bool


class FolderTreeNode(BaseModel):
    """
    Noeud récursif de l'arborescence.
    """
    id: UUID
    name: str
    parent_id: Optional[UUID]
    created_at: str
    documents: List[FolderTreeDocument]
    children: List["FolderTreeNode"]


FolderTreeNode.model_rebuild()


# ============================================================
# Helpers
# ============================================================

async def get_folder_or_404(db: AsyncSession, folder_id: UUID) -> Folder:
    """
    Récupère un dossier par son ID ou lève une 404.
    """
    result = await db.execute(
        select(Folder).where(Folder.id == folder_id)
    )
    folder = result.scalar_one_or_none()

    if not folder:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Dossier introuvable"
        )

    return folder


async def count_documents_in_folder(db: AsyncSession, folder_id: UUID) -> int:
    """
    Compte le nombre de documents actifs rattachés à un dossier.
    """
    result = await db.execute(
        select(func.count(Document.id)).where(
            Document.folder_id == folder_id,
            Document.is_active == True  # noqa: E712
        )
    )
    count = result.scalar() or 0
    return count


def serialize_folder_response(folder: Folder, documents_count: int) -> FolderResponse:
    """
    Sérialise un dossier en FolderResponse.
    """
    return FolderResponse(
        id=folder.id,
        name=folder.name,
        parent_id=folder.parent_id,
        created_at=folder.created_at.isoformat(),
        documents_count=documents_count,
    )


def build_folder_tree(
    folders: list[Folder],
    documents: list[Document]
) -> list[FolderTreeNode]:
    """
    Construit une arborescence de dossiers avec documents inclus.

    Étapes :
    1. créer une map folder_id -> node
    2. injecter les documents dans le bon noeud
    3. rattacher les enfants à leurs parents
    4. retourner uniquement les racines
    """
    node_map: dict[UUID, FolderTreeNode] = {}

    # --------------------------------------------------------
    # 1) Création de tous les noeuds
    # --------------------------------------------------------
    for folder in folders:
        node_map[folder.id] = FolderTreeNode(
            id=folder.id,
            name=folder.name,
            parent_id=folder.parent_id,
            created_at=folder.created_at.isoformat(),
            documents=[],
            children=[],
        )

    # --------------------------------------------------------
    # 2) Injection des documents actifs dans leur dossier
    # --------------------------------------------------------
    for doc in documents:
        if doc.folder_id and doc.folder_id in node_map:
            node_map[doc.folder_id].documents.append(
                FolderTreeDocument(
                    id=doc.id,
                    original_filename=doc.original_filename,
                    mime_type=doc.mime_type,
                    size=doc.size,
                    uploaded_at=doc.uploaded_at.isoformat() if doc.uploaded_at else None,
                    is_active=doc.is_active,
                )
            )

    # --------------------------------------------------------
    # 3) Construction parent -> enfants
    # --------------------------------------------------------
    roots: list[FolderTreeNode] = []

    for node in node_map.values():
        if node.parent_id and node.parent_id in node_map:
            node_map[node.parent_id].children.append(node)
        else:
            roots.append(node)

    return roots


async def folder_is_descendant_of(
    db: AsyncSession,
    folder_id: UUID,
    potential_parent_id: UUID
) -> bool:
    """
    Vérifie si potential_parent_id est un descendant de folder_id.

    Pourquoi :
    - pour éviter les boucles de type :
      A -> B -> C -> A
    """
    current_id = potential_parent_id

    while current_id is not None:
        result = await db.execute(
            select(Folder).where(Folder.id == current_id)
        )
        current_folder = result.scalar_one_or_none()

        if not current_folder:
            return False

        if current_folder.id == folder_id:
            return True

        current_id = current_folder.parent_id

    return False


# ============================================================
# GET — Liste plate des dossiers
# ============================================================

@router.get("", response_model=list[FolderResponse])
async def list_folders(
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(get_current_admin),
):
    """
    Retourne tous les dossiers sous forme de liste plate.
    """
    result = await db.execute(
        select(Folder).order_by(Folder.name.asc())
    )
    folders = result.scalars().all()

    response: list[FolderResponse] = []

    for folder in folders:
        documents_count = await count_documents_in_folder(db, folder.id)
        response.append(serialize_folder_response(folder, documents_count))

    return response


# ============================================================
# GET — Arborescence complète
# ============================================================

@router.get("/tree", response_model=list[FolderTreeNode])
async def get_folders_tree(
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(get_current_admin),
):
    """
    Retourne l'arborescence complète des dossiers avec les documents actifs.
    """
    folders_result = await db.execute(
        select(Folder).order_by(Folder.name.asc())
    )
    folders = folders_result.scalars().all()

    # --------------------------------------------------------
    # CORRECTION :
    # on ne remonte que les documents actifs
    # --------------------------------------------------------
    documents_result = await db.execute(
        select(Document).where(
            Document.folder_id.is_not(None),
            Document.is_active == True  # noqa: E712
        )
    )
    documents = documents_result.scalars().all()

    return build_folder_tree(list(folders), list(documents))


# ============================================================
# POST — Créer un dossier
# ============================================================

@router.post("", response_model=FolderResponse)
async def create_folder(
    request: FolderCreate,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(get_current_admin),
):
    """
    Crée un nouveau dossier.
    """
    if request.parent_id is not None:
        await get_folder_or_404(db, request.parent_id)

    folder = Folder(
        name=request.name.strip(),
        parent_id=request.parent_id
    )

    db.add(folder)
    await db.commit()
    await db.refresh(folder)

    return serialize_folder_response(folder, documents_count=0)


# ============================================================
# PATCH — Modifier un dossier
# ============================================================

@router.patch("/{folder_id}", response_model=FolderResponse)
async def update_folder(
    folder_id: UUID,
    request: FolderUpdate,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(get_current_admin),
):
    """
    Met à jour un dossier :
    - nom
    - parent
    """
    folder = await get_folder_or_404(db, folder_id)

    if request.name is not None:
        folder.name = request.name.strip()

    if request.parent_id is not None:
        if request.parent_id == folder.id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Un dossier ne peut pas être son propre parent"
            )

        await get_folder_or_404(db, request.parent_id)

        is_cycle = await folder_is_descendant_of(db, folder.id, request.parent_id)
        if is_cycle:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Impossible de déplacer un dossier dans un de ses sous-dossiers"
            )

        folder.parent_id = request.parent_id

    await db.commit()
    await db.refresh(folder)

    documents_count = await count_documents_in_folder(db, folder.id)
    return serialize_folder_response(folder, documents_count)


# ============================================================
# DELETE — Supprimer un dossier
# ============================================================

@router.delete("/{folder_id}")
async def delete_folder(
    folder_id: UUID,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(get_current_admin),
):
    """
    Supprime un dossier.

    Règle choisie :
    - les documents rattachés au dossier sont détachés (folder_id = NULL)
    - les sous-dossiers sont supprimés via ON DELETE CASCADE si parent direct
    """
    folder = await get_folder_or_404(db, folder_id)

    # --------------------------------------------------------
    # Détacher les documents du dossier avant suppression
    # --------------------------------------------------------
    documents_result = await db.execute(
        select(Document).where(Document.folder_id == folder.id)
    )
    documents = documents_result.scalars().all()

    for doc in documents:
        doc.folder_id = None

    await db.delete(folder)
    await db.commit()

    return {"message": "Dossier supprimé avec succès"}