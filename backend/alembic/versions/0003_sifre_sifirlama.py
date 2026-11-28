"""Şifre sıfırlama: sifre_sifirlamalar tablosu ve kullanicilar.sifre_degisme

Revision ID: 0003
Revises: 0002
Create Date: 2026-11-28 12:00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = '0003'
down_revision: Union[str, Sequence[str], None] = '0002'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('kullanicilar', sa.Column('sifre_degisme', sa.DateTime(timezone=True), nullable=True))
    op.create_table('sifre_sifirlamalar',
    sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
    sa.Column('kullanici_id', sa.String(length=36), nullable=False),
    sa.Column('anahtar_ozet', sa.String(length=64), nullable=False),
    sa.Column('olusturma', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('bitis', sa.DateTime(timezone=True), nullable=False),
    sa.Column('kullanildi', sa.DateTime(timezone=True), nullable=True),
    sa.ForeignKeyConstraint(['kullanici_id'], ['kullanicilar.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('anahtar_ozet')
    )
    op.create_index(op.f('ix_sifre_sifirlamalar_kullanici_id'), 'sifre_sifirlamalar', ['kullanici_id'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_sifre_sifirlamalar_kullanici_id'), table_name='sifre_sifirlamalar')
    op.drop_table('sifre_sifirlamalar')
    op.drop_column('kullanicilar', 'sifre_degisme')
