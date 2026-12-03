"""vector 확장과 테이블 5개 (docs/db-schema.md v0.1.0).

Revision ID: 0001
Revises:
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.create_table('incidents',
    sa.Column('incident_id', sa.Text(), nullable=False),
    sa.Column('title', sa.Text(), nullable=False),
    sa.Column('status', sa.Text(), nullable=False),
    sa.Column('started_at', postgresql.TIMESTAMP(timezone=True), nullable=False),
    sa.Column('ended_at', postgresql.TIMESTAMP(timezone=True), nullable=True),
    sa.Column('topic_pack', sa.Text(), nullable=False),
    sa.Column('created_at', postgresql.TIMESTAMP(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', postgresql.TIMESTAMP(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("status IN ('ongoing', 'resolved')", name='ck_incidents_status'),
    sa.PrimaryKeyConstraint('incident_id', name=op.f('pk_incidents'))
    )
    op.create_table('lenses',
    sa.Column('lens_id', sa.Text(), nullable=False),
    sa.Column('name', sa.Text(), nullable=False),
    sa.Column('topic_pack', sa.Text(), nullable=False),
    sa.Column('is_default', sa.Boolean(), nullable=False),
    sa.Column('origin', sa.Text(), nullable=False),
    sa.Column('sort_order', sa.Integer(), nullable=False),
    sa.Column('config', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('created_at', postgresql.TIMESTAMP(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', postgresql.TIMESTAMP(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("origin IN ('pack', 'studio')", name='ck_lenses_origin'),
    sa.PrimaryKeyConstraint('lens_id', name=op.f('pk_lenses'))
    )
    op.create_table('chunks',
    sa.Column('id', sa.BigInteger(), sa.Identity(always=True), nullable=False),
    sa.Column('incident_id', sa.Text(), nullable=True),
    sa.Column('source_type', sa.Text(), nullable=False),
    sa.Column('source_ref', sa.Text(), nullable=False),
    sa.Column('content', sa.Text(), nullable=False),
    sa.Column('search_tokens', sa.Text(), nullable=False),
    sa.Column('occurred_at', postgresql.TIMESTAMP(timezone=True), nullable=True),
    sa.Column('visibility', sa.Text(), nullable=False),
    sa.Column('created_at', postgresql.TIMESTAMP(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', postgresql.TIMESTAMP(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("source_type IN ('log', 'alert', 'deploy', 'commit', 'ticket', 'runbook', 'voc')", name='ck_chunks_source_type'),
    sa.CheckConstraint("visibility IN ('public', 'cs', 'internal')", name='ck_chunks_visibility'),
    sa.ForeignKeyConstraint(['incident_id'], ['incidents.incident_id'], name='fk_chunks_incidents', ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_chunks')),
    sa.UniqueConstraint('source_ref', name='uq_chunks_source_ref')
    )
    op.create_index('ix_chunks_incident_id', 'chunks', ['incident_id'], unique=False)
    op.create_index('ix_chunks_source_type', 'chunks', ['source_type'], unique=False)
    op.create_table('facts',
    sa.Column('fact_id', sa.Text(), nullable=False),
    sa.Column('incident_id', sa.Text(), nullable=False),
    sa.Column('type', sa.Text(), nullable=False),
    sa.Column('statement', sa.Text(), nullable=False),
    sa.Column('visibility', sa.Text(), nullable=False),
    sa.Column('fact_values', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('conflicts', postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'[]'::jsonb"), nullable=False),
    sa.Column('confidence', sa.REAL(), nullable=False),
    sa.Column('related_fact_ids', postgresql.ARRAY(sa.Text()), server_default=sa.text("'{}'::text[]"), nullable=False),
    sa.Column('created_at', postgresql.TIMESTAMP(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', postgresql.TIMESTAMP(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("visibility IN ('public', 'cs', 'internal')", name='ck_facts_visibility'),
    sa.CheckConstraint('confidence >= 0 AND confidence <= 1', name='ck_facts_confidence'),
    sa.ForeignKeyConstraint(['incident_id'], ['incidents.incident_id'], name='fk_facts_incidents', ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('fact_id', name=op.f('pk_facts'))
    )
    op.create_index('ix_facts_incident_id', 'facts', ['incident_id'], unique=False)
    op.create_index('ix_facts_type', 'facts', ['type'], unique=False)
    op.create_table('fact_sources',
    sa.Column('id', sa.BigInteger(), sa.Identity(always=True), nullable=False),
    sa.Column('fact_id', sa.Text(), nullable=False),
    sa.Column('chunk_id', sa.BigInteger(), nullable=False),
    sa.Column('excerpt', sa.Text(), nullable=False),
    sa.Column('created_at', postgresql.TIMESTAMP(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', postgresql.TIMESTAMP(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['chunk_id'], ['chunks.id'], name='fk_fact_sources_chunks', ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['fact_id'], ['facts.fact_id'], name='fk_fact_sources_facts', ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_fact_sources')),
    sa.UniqueConstraint('fact_id', 'chunk_id', name='uq_fact_sources_fact_id_chunk_id')
    )


def downgrade() -> None:
    op.drop_table('fact_sources')
    op.drop_index('ix_facts_type', table_name='facts')
    op.drop_index('ix_facts_incident_id', table_name='facts')
    op.drop_table('facts')
    op.drop_index('ix_chunks_source_type', table_name='chunks')
    op.drop_index('ix_chunks_incident_id', table_name='chunks')
    op.drop_table('chunks')
    op.drop_table('lenses')
    op.drop_table('incidents')
