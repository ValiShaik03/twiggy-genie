BEGIN;
CREATE TABLE twiggy.chat_conversations (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES twiggy.users(id) ON DELETE CASCADE,
    state jsonb NOT NULL DEFAULT '{}'::jsonb,
    updated_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE(id,user_id)
);
CREATE INDEX chat_conversations_user_idx ON twiggy.chat_conversations(user_id);
CREATE TABLE twiggy.chat_requests (
    user_id uuid NOT NULL REFERENCES twiggy.users(id) ON DELETE CASCADE,
    request_id uuid NOT NULL,
    conversation_id uuid NOT NULL,
    message_hash text NOT NULL,
    response jsonb,
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY(user_id,request_id),
    FOREIGN KEY(conversation_id,user_id) REFERENCES twiggy.chat_conversations(id,user_id) ON DELETE CASCADE
);
REVOKE ALL ON twiggy.chat_conversations,twiggy.chat_requests FROM PUBLIC,anon,authenticated;
COMMIT;
