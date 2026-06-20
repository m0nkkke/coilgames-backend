import pytest
from chat import Message
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession


class TestChatAPI:
    """Тесты для API чата"""

    @pytest.mark.asyncio
    async def test_send_message_creates_new_session(
        self,
        client: AsyncClient,
        authenticated_user_headers: dict,
    ):
        """Тест: отправка сообщения создает новую сессию"""
        response = await client.post(
            "/api/v1/chat/send",
            json={"message": "Привет!"},
            headers=authenticated_user_headers,
        )

        assert response.status_code == 200
        data = response.json()

        assert "session_id" in data
        assert data["user_message"]["role"] == "user"
        assert data["user_message"]["content"] == "Привет!"
        assert data["assistant_message"]["role"] == "assistant"
        assert data["assistant_message"]["content"] is not None
        assert data["ai_metrics"] is not None

    @pytest.mark.asyncio
    async def test_send_message_with_existing_session(
        self,
        client: AsyncClient,
        authenticated_user_headers: dict,
    ):
        """Тест: отправка сообщения в существующую сессию"""
        # Создаем первое сообщение (создается сессия)
        response1 = await client.post(
            "/api/v1/chat/send",
            json={"message": "Первое сообщение"},
            headers=authenticated_user_headers,
        )
        session_id = response1.json()["session_id"]

        # Отправляем второе сообщение в ту же сессию
        response2 = await client.post(
            "/api/v1/chat/send",
            json={
                "message": "Второе сообщение",
                "session_id": session_id,
            },
            headers=authenticated_user_headers,
        )

        assert response2.status_code == 200
        data = response2.json()
        assert data["session_id"] == session_id
        assert data["user_message"]["content"] == "Второе сообщение"

    @pytest.mark.asyncio
    async def test_send_message_to_nonexistent_session(
        self,
        client: AsyncClient,
        authenticated_user_headers: dict,
    ):
        """Тест: отправка сообщения в несуществующую сессию"""
        response = await client.post(
            "/api/v1/chat/send",
            json={
                "message": "Тест",
                "session_id": 99999,
            },
            headers=authenticated_user_headers,
        )

        assert response.status_code == 404
        assert "not found" in response.json()["detail"].lower()

    @pytest.mark.asyncio
    async def test_get_active_session_none(
        self,
        client: AsyncClient,
        authenticated_user_headers: dict,
    ):
        """Тест: получение активной сессии, когда её нет"""
        response = await client.get(
            "/api/v1/chat/session/active",
            headers=authenticated_user_headers,
        )

        assert response.status_code == 200
        assert response.json() is None

    @pytest.mark.asyncio
    async def test_get_active_session_exists(
        self,
        client: AsyncClient,
        authenticated_user_headers: dict,
    ):
        """Тест: получение активной сессии"""
        # Создаем сессию через отправку сообщения
        await client.post(
            "/api/v1/chat/send",
            json={"message": "Тест"},
            headers=authenticated_user_headers,
        )

        # Получаем активную сессию
        response = await client.get(
            "/api/v1/chat/session/active",
            headers=authenticated_user_headers,
        )

        assert response.status_code == 200
        data = response.json()
        assert data is not None
        assert data["is_active"] is True
        assert "messages" in data

    @pytest.mark.asyncio
    async def test_create_new_session(
        self,
        client: AsyncClient,
        authenticated_user_headers: dict,
    ):
        """Тест: создание новой сессии"""
        response = await client.post(
            "/api/v1/chat/session/new",
            headers=authenticated_user_headers,
        )

        assert response.status_code == 200
        data = response.json()
        assert data["is_active"] is True
        assert data["ended_at"] is None
        assert data["messages"] == []

    @pytest.mark.asyncio
    async def test_create_new_session_deactivates_old(
        self,
        client: AsyncClient,
        authenticated_user_headers: dict,
    ):
        """Тест: создание новой сессии деактивирует старую"""
        # Создаем первую сессию
        response1 = await client.post(
            "/api/v1/chat/session/new",
            headers=authenticated_user_headers,
        )
        session1_id = response1.json()["id"]

        # Создаем вторую сессию
        response2 = await client.post(
            "/api/v1/chat/session/new",
            headers=authenticated_user_headers,
        )
        session2_id = response2.json()["id"]

        assert session1_id != session2_id

        # Проверяем, что первая сессия деактивирована
        response_old = await client.get(
            f"/api/v1/chat/session/{session1_id}",
            headers=authenticated_user_headers,
        )
        assert response_old.json()["is_active"] is False

    @pytest.mark.asyncio
    async def test_close_session(
        self,
        client: AsyncClient,
        authenticated_user_headers: dict,
    ):
        """Тест: закрытие сессии"""
        # Создаем сессию
        response = await client.post(
            "/api/v1/chat/session/new",
            headers=authenticated_user_headers,
        )
        session_id = response.json()["id"]

        # Закрываем сессию
        close_response = await client.post(
            f"/api/v1/chat/session/{session_id}/close",
            headers=authenticated_user_headers,
        )

        assert close_response.status_code == 200
        data = close_response.json()
        assert data["is_active"] is False
        assert data["ended_at"] is not None

    @pytest.mark.asyncio
    async def test_close_nonexistent_session(
        self,
        client: AsyncClient,
        authenticated_user_headers: dict,
    ):
        """Тест: закрытие несуществующей сессии"""
        response = await client.post(
            "/api/v1/chat/session/99999/close",
            headers=authenticated_user_headers,
        )

        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_send_message_to_closed_session(
        self,
        client: AsyncClient,
        authenticated_user_headers: dict,
    ):
        """Тест: отправка сообщения в закрытую сессию"""
        # Создаем и закрываем сессию
        response = await client.post(
            "/api/v1/chat/session/new",
            headers=authenticated_user_headers,
        )
        session_id = response.json()["id"]

        await client.post(
            f"/api/v1/chat/session/{session_id}/close",
            headers=authenticated_user_headers,
        )

        # Пытаемся отправить сообщение
        response = await client.post(
            "/api/v1/chat/send",
            json={
                "message": "Тест",
                "session_id": session_id,
            },
            headers=authenticated_user_headers,
        )

        assert response.status_code == 400
        assert "not active" in response.json()["detail"].lower()

    @pytest.mark.asyncio
    async def test_get_session_with_messages(
        self,
        client: AsyncClient,
        authenticated_user_headers: dict,
    ):
        """Тест: получение сессии со всеми сообщениями"""
        # Создаем сессию и отправляем несколько сообщений
        response1 = await client.post(
            "/api/v1/chat/send",
            json={"message": "Сообщение 1"},
            headers=authenticated_user_headers,
        )
        session_id = response1.json()["session_id"]

        await client.post(
            "/api/v1/chat/send",
            json={
                "message": "Сообщение 2",
                "session_id": session_id,
            },
            headers=authenticated_user_headers,
        )

        # Получаем сессию
        response = await client.get(
            f"/api/v1/chat/session/{session_id}",
            headers=authenticated_user_headers,
        )

        assert response.status_code == 200
        data = response.json()
        assert len(data["messages"]) == 4  # 2 от пользователя + 2 от AI

    @pytest.mark.asyncio
    async def test_get_user_sessions_list(
        self,
        client: AsyncClient,
        authenticated_user_headers: dict,
    ):
        """Тест: получение списка сессий пользователя"""
        # Создаем несколько сессий
        for i in range(3):
            await client.post(
                "/api/v1/chat/send",
                json={"message": f"Сообщение {i}"},
                headers=authenticated_user_headers,
            )
            await client.post(
                "/api/v1/chat/session/new",
                headers=authenticated_user_headers,
            )

        # Получаем список сессий
        response = await client.get(
            "/api/v1/chat/sessions",
            headers=authenticated_user_headers,
        )

        assert response.status_code == 200
        data = response.json()
        assert len(data) >= 3

        # Проверяем структуру
        for session in data:
            assert "id" in session
            assert "started_at" in session
            assert "is_active" in session
            assert "message_count" in session

    @pytest.mark.asyncio
    async def test_get_sessions_pagination(
        self,
        client: AsyncClient,
        authenticated_user_headers: dict,
    ):
        """Тест: пагинация списка сессий"""
        # Создаем 5 сессий
        for _i in range(5):
            await client.post(
                "/api/v1/chat/session/new",
                headers=authenticated_user_headers,
            )

        # Получаем первые 2
        response1 = await client.get(
            "/api/v1/chat/sessions?limit=2",
            headers=authenticated_user_headers,
        )
        assert len(response1.json()) == 2

        # Получаем следующие 2
        response2 = await client.get(
            "/api/v1/chat/sessions?skip=2&limit=2",
            headers=authenticated_user_headers,
        )
        assert len(response2.json()) == 2

        # Проверяем, что это разные сессии
        ids1 = {s["id"] for s in response1.json()}
        ids2 = {s["id"] for s in response2.json()}
        assert ids1.isdisjoint(ids2)

    @pytest.mark.asyncio
    async def test_delete_session(
        self,
        client: AsyncClient,
        authenticated_user_headers: dict,
    ):
        """Тест: удаление сессии"""
        # Создаем сессию
        response = await client.post(
            "/api/v1/chat/session/new",
            headers=authenticated_user_headers,
        )
        session_id = response.json()["id"]

        # Удаляем сессию
        delete_response = await client.delete(
            f"/api/v1/chat/session/{session_id}",
            headers=authenticated_user_headers,
        )

        assert delete_response.status_code == 204

        # Проверяем, что сессия удалена
        get_response = await client.get(
            f"/api/v1/chat/session/{session_id}",
            headers=authenticated_user_headers,
        )
        assert get_response.status_code == 404

    @pytest.mark.asyncio
    async def test_delete_nonexistent_session(
        self,
        client: AsyncClient,
        authenticated_user_headers: dict,
    ):
        """Тест: удаление несуществующей сессии"""
        response = await client.delete(
            "/api/v1/chat/session/99999",
            headers=authenticated_user_headers,
        )

        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_user_cannot_access_other_user_session(
        self,
        client: AsyncClient,
        authenticated_user_headers: dict,
        another_user_headers: dict,
    ):
        """Тест: пользователь не может получить доступ к чужой сессии"""
        # Первый пользователь создает сессию
        response = await client.post(
            "/api/v1/chat/session/new",
            headers=authenticated_user_headers,
        )
        session_id = response.json()["id"]

        # Второй пользователь пытается получить доступ
        response = await client.get(
            f"/api/v1/chat/session/{session_id}",
            headers=another_user_headers,
        )

        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_unauthorized_access(
        self,
        client: AsyncClient,
    ):
        """Тест: неавторизованный доступ запрещен"""
        endpoints = [
            ("POST", "/api/v1/chat/send", {"message": "test"}),
            ("GET", "/api/v1/chat/session/active", None),
            ("POST", "/api/v1/chat/session/new", None),
            ("GET", "/api/v1/chat/sessions", None),
        ]

        for method, url, json_data in endpoints:
            if method == "POST":
                response = await client.post(url, json=json_data)
            else:
                response = await client.get(url)

            assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_message_validation(
        self,
        client: AsyncClient,
        authenticated_user_headers: dict,
    ):
        """Тест: валидация сообщений"""
        # Пустое сообщение
        response = await client.post(
            "/api/v1/chat/send",
            json={"message": ""},
            headers=authenticated_user_headers,
        )
        assert response.status_code == 422

        # Слишком длинное сообщение
        long_message = "a" * 10001
        response = await client.post(
            "/api/v1/chat/send",
            json={"message": long_message},
            headers=authenticated_user_headers,
        )
        assert response.status_code == 422


class TestChatCRUD:
    """Тесты для CRUD операций чата"""

    @pytest.mark.asyncio
    async def test_messages_deleted_with_session(
        self,
        db_session: AsyncSession,
        test_user,
    ):
        """Тест: сообщения удаляются вместе с сессией (cascade)"""
        from crud.chat import chat_crud

        # Создаем сессию с сообщениями
        session = await chat_crud.create_session(db_session, test_user.id)

        from schemas.chat import MessageCreate

        await chat_crud.add_message(
            db_session,
            session.id,
            MessageCreate(role="user", content="Тест"),
        )

        # Удаляем сессию
        await chat_crud.delete_session(db_session, session.id, test_user.id)

        # Проверяем, что сообщения тоже удалены
        from sqlalchemy import select

        result = await db_session.execute(select(Message).where(Message.session_id == session.id))
        messages = result.scalars().all()
        assert len(messages) == 0

    @pytest.mark.asyncio
    async def test_ai_metrics_saved(
        self,
        db_session: AsyncSession,
        test_user,
    ):
        """Тест: метрики AI сохраняются корректно"""
        from crud.chat import chat_crud
        from schemas.chat import AIResponseCreate

        session = await chat_crud.create_session(db_session, test_user.id)

        metrics = await chat_crud.add_ai_response_metrics(
            db_session,
            AIResponseCreate(
                session_id=session.id,
                model_name="test-model",
                tokens_used=100,
                latency_ms=250,
            ),
        )

        assert metrics.model_name == "test-model"
        assert metrics.tokens_used == 100
        assert metrics.latency_ms == 250
