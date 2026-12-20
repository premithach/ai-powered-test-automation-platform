// Start Vite on 127.0.0.1:5173, then run npx playwright test workspace.spec.js.
const {test, expect} = require('@playwright/test')

test.beforeEach(async ({page}) => {
  await page.addInitScript(() => sessionStorage.setItem('testflow-token', 'fixture-only'))
  const requirement = {id:'r',title:'Account access',description:'Customers can access their account.',status:'Draft',created_at:'2026-12-01'}
  const run = {id:'run',status:'failed',title:'Account access',summary:'Timeout',created_at:'2026-12-01',total:1,passed:0,failed:1}
  const repo = {id:'repo',full_name:'sample/app',file_count:1,default_branch:'main'}
  const data = {
    'auth/me': {id:'user',name:'Test user',email:'qa@example.test'},
    'auth/archives':[], 'auth/shared':[], 'projects/p/viewers':[],
    projects: [{id:'p',name:'Sample project'}],
    'projects/p/requirements':[requirement],
    'projects/p/reports':{requirements:1,executions:[run],mapping:[{id:'r',title:requirement.title,total:0}]},
    'projects/p/scripts':[],
    'projects/p/runner':{enabled:true},
    'projects/p/executions':[run],
    'projects/p/executions/run/investigate':{evidence:['Timeout observed'],classification:'Unknown'},
    'projects/p/repositories':[],
    'requirements/r/test-cases':[],
    'requirements/r/analyze':{clarification_needed:['How long does the session last?']},
    'github/repositories':{connected:true,repositories:['sample/app']},
    'repositories/repo/index':{...repo,file_count:2},
  }
  await page.route('**/api/v1/**', async route => {
    const req = route.request()
    const path = new URL(req.url()).pathname.slice('/api/v1/'.length)
    if (path === 'projects/p/repositories' && req.method() === 'POST') {
      expect(req.postDataJSON().url).toBe('https://github.com/sample/app')
      return route.fulfill({json:repo})
    }
    if (!(path in data)) return route.fulfill({status:404,json:{detail:'Unknown fixture'}})
    return route.fulfill({json:data[path]})
  })
  await page.goto('http://127.0.0.1:5173')
  await expect(page.locator('.overview')).toBeVisible()
})

test('open uncovered requirement, review questions and investigate a failed run', async ({page})=>{
  const click = name => page.getByRole('button',{name,exact:true}).first().click()
  await click('Reports')
  await page.getByText('No tests',{exact:true}).click()
  await click('Analyze requirement')
  await click('Start review')
  await expect(page.getByText('How long does the session last?')).toBeVisible()
  await page.keyboard.press('Escape')
  await expect(page.getByRole('dialog')).toHaveCount(0)
  await click('Executions')
  await click('Investigate failure')
  await click('Start review')
  await expect(page.getByText('Timeout observed')).toBeVisible()
})

test('browse, select and refresh a repository',async ({page})=>{
  const click = name => page.getByRole('button',{name,exact:true}).first().click()
  await click('Repositories')
  await click('Connect GitHub repo')
  await click('Browse GitHub repositories')
  await page.getByRole('combobox',{name:'Accessible repositories'}).click()
  await page.getByRole('option',{name:'sample/app'}).click()
  await page.getByRole('dialog').getByRole('button',{name:'Connect repository'}).click()
  await click('Refresh index')
  await expect(page.getByText(/branch main · 2 indexed files/)).toBeVisible()
})


test('workspace frame and navigation stay anchored through tab changes and scrolling',async({page})=>{
  await page.getByRole('button',{name:'Workspace settings'}).click()
  const dialog=page.locator('.workspace-manager')
  const menu=dialog.locator('.manager-tabs')
  for (const width of [1440,860,390,320]) {
    await page.setViewportSize({width,height:720})
    const frame=await dialog.boundingBox()
    const nav=await menu.boundingBox()
    for (const name of ['Profile','Access','Archives','Shared','Profile']) {
      await menu.getByRole('button',{name,exact:true}).click()
      await dialog.locator('.manager-content').hover()
      await page.mouse.wheel(420,240)
      await page.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve))))
      expect(await dialog.boundingBox()).toEqual(frame)
      expect(await menu.boundingBox()).toEqual(nav)
      for(const el of [dialog,menu,dialog.locator('.manager-content')]){
        expect(await el.evaluate(node=>node.scrollWidth-node.clientWidth+node.scrollLeft)).toBe(0)
      }
    }
  }
  await page.keyboard.press('Escape')
  await expect(dialog).toHaveCount(0)
})
