// Formulários com data-api são enviados como JSON e mostram o resultado na própria página.

const currency = new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'BRL' });

function showMessage(form, text, success) {
    const message = form.querySelector('.message');
    message.textContent = text;
    message.className = `message ${success ? 'success' : 'error'}`;
    message.hidden = false;
}

async function submitForm(form) {
    const response = await fetch(form.dataset.api, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(Object.fromEntries(new FormData(form))),
    });
    if (response.status === 401) {
        window.location.href = '/';
        return;
    }

    const result = await response.json();
    if (result.success) {
        if (form.dataset.redirect) {
            window.location.href = form.dataset.redirect;
            return;
        }
        if ('new_balance' in result) {
            document.getElementById('balance').textContent = currency.format(result.new_balance);
        }
        if (!('keepValues' in form.dataset)) {
            form.reset();
        }
    }
    showMessage(form, result.message, result.success);
}

document.querySelectorAll('form[data-api]').forEach((form) => {
    form.addEventListener('reset', () => {
        form.querySelector('.message').hidden = true;
    });

    form.addEventListener('submit', async (event) => {
        event.preventDefault();
        if (form.dataset.confirm && !window.confirm(form.dataset.confirm)) {
            return;
        }

        // Evita enviar a mesma operação duas vezes com cliques repetidos.
        const button = form.querySelector('[type="submit"]');
        button.disabled = true;
        try {
            await submitForm(form);
        } catch {
            showMessage(form, 'Não foi possível concluir a operação. Tente novamente mais tarde.', false);
        } finally {
            button.disabled = false;
        }
    });
});
