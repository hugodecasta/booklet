const dropzone = document.getElementById('dropzone')
const fileInput = document.getElementById('fileInput')
const fileName = document.getElementById('fileName')
const form = document.getElementById('imposeForm')
const submitBtn = document.getElementById('submitBtn')
const statusBox = document.getElementById('status')
const statusText = document.getElementById('statusText')
const schemeSelect = document.getElementById('scheme')
const bleedInput = document.getElementById('bleed')
const paddingInput = document.getElementById('padding')
const cutmarksInput = document.getElementById('cutmarks')

let selectedFile = null

function setStatus(text) {
    statusText.textContent = text
}

function showStatus(show) {
    statusBox.classList.toggle('hidden', !show)
}

function enableSubmit() {
    submitBtn.disabled = !selectedFile
}

dropzone.addEventListener('click', () => fileInput.click())

dropzone.addEventListener('dragover', e => { e.preventDefault(); dropzone.classList.add('drag') })
dropzone.addEventListener('dragleave', e => { dropzone.classList.remove('drag') })
dropzone.addEventListener('drop', e => {
    e.preventDefault()
    dropzone.classList.remove('drag')
    if (e.dataTransfer.files.length) {
        const f = e.dataTransfer.files[0]
        if (f.type !== 'application/pdf') return alert('Please select a PDF file')
        selectedFile = f; fileName.textContent = f.name; enableSubmit()
    }
})

fileInput.addEventListener('change', e => {
    if (fileInput.files.length) {
        const f = fileInput.files[0]
        if (f.type !== 'application/pdf') return alert('Please select a PDF file')
        selectedFile = f; fileName.textContent = f.name; enableSubmit()
    }
})

form.addEventListener('submit', async e => {
    e.preventDefault()
    if (!selectedFile) return
    showStatus(true); setStatus('Uploading...')
    submitBtn.disabled = true
    try {
        const fd = new FormData()
        fd.append('file', selectedFile)
        fd.append('scheme', schemeSelect.value)
        fd.append('bleed', bleedInput.value || '0')
        fd.append('padding', paddingInput.value || '0')
        if (cutmarksInput.checked) fd.append('cutmarks', 'true')
        const res = await fetch('/api/makepdf', { method: 'POST', body: fd })
        if (!res.ok) {
            let msg = 'Server error'
            try { const j = await res.json(); if (j.detail) msg = j.detail } catch (_) { }
            throw new Error(msg)
        }
        setStatus('Processing...')
        const data = await res.json()
        // Begin download
        setStatus('Downloading...')
        const dl = await fetch('/api/download/' + data.file)
        if (!dl.ok) throw new Error('Fichier introuvable')
        const blob = await dl.blob()
        const url = URL.createObjectURL(blob)
        const a = document.createElement('a')
        a.href = url; a.download = selectedFile.name.replace(/\.pdf$/i, '') + '-booklet-' + schemeSelect.value + '.pdf'
        document.body.appendChild(a); a.click(); a.remove()
        setStatus('Done. File will be deleted from server soon.')
        setTimeout(() => { URL.revokeObjectURL(url); showStatus(false); submitBtn.disabled = false }, 4000)
    } catch (err) {
        console.error(err)
        setStatus('Error: ' + err.message)
        submitBtn.disabled = false
    }
})
